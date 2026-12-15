# Purpose: 텃밭마을 게임이 서버 저장을 쓸 때 판 불러오기 · 옮기기 · 손댄 표시 · 적기를 본다.

"""게임 문서의 저장 자리(`frontend/village/draw.js` · `net.js`)를 node 에서 그대로 들여, 부모 다리와
이 브라우저의 저장소를 흉내 내 돌린다. 캔버스 · DOM 은 쓰지 않는다.

- 다리에 서버 저장이 없으면(`store` 없음 · null) 앞처럼 이 브라우저의 v2 열쇠에 쓴다.
- 있으면 이 브라우저의 열쇠에는 쓰지도 지우지도 않는다. 서버에 판이 없을 때만 v2 · v1 을 읽어
  옮기고(손댄 것으로 친다), 그것도 없으면 손대기 전에는 어디에도 적지 않는다.
- 날 넘김 · 앞날로 적힌 출석을 오늘로 고치기는 손댄 것이 아니다 — 열어만 둔 PC 가 다른 PC 의 농장을
  덮지 않게 하는 갈래가 이것이다.
- 새 사람의 첫 모습은 이웃에게 나가므로 이웃이 이미 아는 별명에서만 나온다.
- 앞뒤로 가기에 쥐인 문서는 되살아날 수 있어 다른 곳의 판을 계속 듣는다.

판 고르기 · 보내기는 `frontend/src/screens/community/storeRules.test.ts` · `store.test.ts`, 실제
화면은 저장소 밖 하네스가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
KEY = "0123456789abcdef"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const shelf = new Map(); let blocked = false, sets = [];
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: (k) => { if (blocked) throw new Error('막힘'); return shelf.get(k) ?? null; },
    setItem: (k, v) => { if (blocked) throw new Error('막힘'); sets.push(k); shelf.set(k, v); },
    removeItem: (k) => { sets.push('-' + k); shelf.delete(k); },
  } });
  globalThis.addEventListener = () => {};
  const { ART, S, SC, NET, UI, store, holdStage } = await import(input.urls.state);
  const Draw = await import(input.urls.draw);
  const Input = await import(input.urls.input);
  const Net = await import(input.urls.net);
  const Scenes = await import(input.urls.scenes);
  const Look = await import(input.urls.look);
  const Save = await import(input.urls.save);
  const Base = await import(input.urls.base);
  const quiet = ['sit', 'net', 'people', 'where', 'log', 'deco', 'hud', 'hotbar'];
  for (const k of quiet) UI[k] = () => {};
  UI.modalOpen = () => false;
  let told = [], toasts = [];
  UI.sys = (m) => told.push(m); UI.toast = (m) => toasts.push(m);
  ART.tree = [null, null, null]; SC.v = Scenes.buildVillage(); S.scene = SC.v; S.sceneKey = 'v';
  const V2 = Save.SAVE_PREFIX + input.key, V1 = Save.OLD_PREFIX + input.key;
  const today = Base.dayNow(), game = (coins, day) => Object.assign(Save.fixSave(null), { coins },
    { farm: Object.assign(Save.fixSave(null).farm, { day: day ?? today }) });

  // 다리 하나 — held 는 서버가 준 판, takes 는 받는가(닫히면 거짓)
  const rig = (held, extra = {}) => {
    const srv = { writes: [], takes: true, held };
    srv.face = {
      read: () => (srv.held ? structuredClone(srv.held) : null),
      write: (save, hand) => {
        if (srv.takes) srv.writes.push({ save: structuredClone(save), hand });
        return srv.takes;
      },
      state: () => 'ok',
      first: () => { const was = extra.first === true; extra.first = false; return was; },
      onLoad: (f) => { srv.load = f; return () => { srv.load = null; }; },
      onLast: (f) => { srv.last = f; return () => { srv.last = null; }; },
    };
    holdStage(null, null, null, null, {
      me: () => ({ by: 'me', saveKey: srv.key ?? input.key }),
      status: () => extra.status ?? 'live', room: {}, onHidden: () => {},
    });
    Object.assign(S, { srv: extra.off ? null : srv.face, saveKey: input.key, dirty: false,
      hand: false, saveGen: 0, saveBig: false, save: null, name: extra.name ?? '' });
    Net.netClose(); store.ok = true; blocked = false; shelf.clear();
    sets = []; told = []; toasts = [];
    return srv;
  };
  const flags = () => [S.dirty, S.hand];
  const out = {};

  // 다리에 서버 저장이 없다 — 이 브라우저의 v2 에 쓴다
  { const r = rig(null, { off: true }), fresh = Draw.loadSave();
    Draw.farmChanged(); Draw.writeSave();
    const { coins, gen } = Save.parseSave(shelf.get(V2), 2);
    out.browser = { fresh, sets, writes: r.writes.length, flags: S.dirty, coins, gen: gen > 0 }; }

  // 서버의 판 — 날 넘김은 손댄 것이 아니고, 심기 · 꾸미기 · 사기는 손댄 것이다
  { const r = rig(game(777, today - 2)); shelf.set(V2, '{"v":2,"coins":1}'); sets = [];
    const got = { fresh: Draw.loadSave(), coins: S.save.coins, start: flags() };
    Draw.checkDay(); got.day = flags(); got.enc = S.farmEnc.length > 0;
    Draw.writeSave(); got.after = flags();
    for (const k of ['farmChanged', 'houseChanged', 'markDirty']) {
      Draw[k](); got[k] = flags(); Draw.writeSave();
    }
    S.save.farm.day = today + 3; Draw.checkDay();
    got.clock = [...flags(), S.save.farm.day === today];
    r.takes = false; Draw.markDirty(); Draw.writeSave(); got.shut = flags();
    got.hands = r.writes.map((w) => w.hand);
    got.days = r.writes.map((w) => w.save.farm.day - today);
    out.server = { ...got, sets, v2: shelf.get(V2) }; }

  // 처음 옮기기 — v2 먼저, 없으면 v1. 한 번 적고 나면 표시가 걷힌다
  out.move = {};
  for (const [why, texts] of Object.entries({
    v2: { [V2]: { ...game(222), gen: 5 }, [V1]: { v: 1, coins: 111 } },
    v1: { [V1]: { v: 1, coins: 111 } },
  })) {
    const r = rig(null);
    for (const [k, v] of Object.entries(texts)) shelf.set(k, JSON.stringify(v));
    const before = JSON.stringify([...shelf]), fresh = Draw.loadSave(), start = flags();
    Draw.writeSave(); if (S.dirty) Draw.writeSave();
    const coins = r.writes.map((w) => [w.save.coins, w.hand]);
    const same = JSON.stringify([...shelf]) === before;
    out.move[why] = { fresh, start, end: flags(), coins, same, sets };
  }

  // 새 사람 — 손대기 전에는 적지 않고, 다시 열어도 같은 모습
  { const r = rig(null, { name: '감자' }), looks = []; let fresh = null;
    for (let i = 0; i < 3; i++) { fresh = Draw.loadSave(); looks.push(S.save.look); }
    Draw.watchSave(); r.last(); const before = r.writes.length, start = flags();
    Draw.checkDay(); Draw.farmChanged(); r.last();
    const after = r.writes.map((w) => w.hand);
    out.fresh = { fresh, start, before, after, looks, sets }; }
  // 첫 모습 — 저장 열쇠(loginid 의 지문)가 달라도 별명이 같으면 같고, 별명이 다르면 다르다
  const firstLook = (name, key) => {
    rig(null, { name }); S.saveKey = key; Draw.loadSave(); return S.save.look;
  };
  const hex = (i) => (i * 2654435761 % 4294967296).toString(16).padStart(8, '0');
  const keys = Array.from({ length: 200 }, (_, i) => hex(i).repeat(2));
  const looks = keys.map((k, i) => firstLook(`이웃 ${i}`, k));
  out.looks = { valid: looks.every(Look.validLook), kinds: new Set(looks).size,
    sameName: new Set(keys.map((k) => firstLook('감자', k))).size,
    spread: [0, 1, 2, 3, 4].map((i) => new Set(looks.map((l) => l[i])).size) };

  // 서버의 판으로 처음 연 브라우저에 옛 농장이 남아 있으면 한 줄 — 없거나 처음이 아니면 조용히
  out.left = {};
  for (const [why, first, texts] of [
    ['v2', true, { [V2]: game(222) }], ['v1', true, { [V1]: { v: 1, coins: 111 } }],
    ['none', true, {}], ['again', false, { [V1]: { v: 1, coins: 111 } }],
  ]) {
    const r = rig(game(777), { first });
    for (const [k, v] of Object.entries(texts)) shelf.set(k, JSON.stringify(v));
    Draw.loadSave(); Draw.watchSave(); Draw.writeSave();
    out.left[why] = { told, coins: S.save.coins, flags: flags(), sets, writes: r.writes.length };
  }

  // 문서가 닫힌다 — 되살아날 수 있으면(persisted) 적되 계속 듣는다
  out.pages = {};
  for (const persisted of [true, false]) {
    const r = rig(game(10)); Draw.loadSave(); Draw.watchSave(); Draw.markDirty();
    Input.onPageHide({ persisted }); r.load?.(game(999));
    out.pages[persisted] = { writes: r.writes.length, coins: S.save.coins };
  }

  // 앞날로 적힌 출석 — 열 때도 다른 곳의 판이 들어올 때도 오늘로 고쳐 적고, 손댄 것은 아니다
  { const ahead = (d) => Object.assign(game(10), { att: { n: 4, d: Base.today() + d, s: 0 } });
    const r = rig(ahead(900)); Draw.loadSave(); const opened = flags(); Draw.writeSave();
    Draw.watchSave(); r.load(ahead(30)); const came = flags(); Draw.writeSave(); Net.netClose();
    const plain = rig(ahead(0)); Draw.loadSave();
    out.ahead = { opened, came, plain: [flags(), plain.writes.length],
      writes: r.writes.map((w) => [w.save.att.n, w.save.att.d - Base.today(), w.hand]) }; }

  // 다른 곳의 판이 온다 — 들고 있던 가구는 손만 놓는다
  { const r = rig(game(10)); Draw.loadSave(); Draw.watchSave();
    S.deco.hold = { t: 'chair', r: 0, from: 'inv' }; Draw.markDirty(); r.load(game(999));
    out.load = { coins: S.save.coins, flags: flags(), hold: S.deco.hold, toasts, sets };
    out.load.writes = r.writes.length;
    Net.netClose(); out.load.off = [r.load, r.last]; }

  // 이 브라우저의 저장이 막혀도 · 밀린 표지여도 다리에 묻는다 · 들고 있는 가구는 제자리로 친다
  { const r = rig(game(10), { status: 'moved' }); Draw.loadSave(); blocked = true; store.ok = false;
    S.save.inv = {}; S.deco.hold = { t: 'chair', r: 0, from: 'inv' };
    Draw.markDirty(); Draw.writeSave(); S.deco.hold = null;
    out.blocked = { inv: r.writes.map((w) => w.save.inv), flags: flags() }; }

  // 너무 큰 판은 적지 않고 한 번만 알린다
  { const r = rig(game(10)); Draw.loadSave(); S.save.later = 'x'.repeat(Save.SAVE_MAX);
    Draw.markDirty(); Draw.writeSave(); Draw.writeSave();
    const big = [r.writes.length, told.length, ...flags()]; delete S.save.later; Draw.writeSave();
    out.big = { big, told, writes: r.writes.length, flags: flags() }; }

  // 다른 사람으로 바뀌면 다리에 더 적지 않는다
  { const r = rig(game(10)); Draw.loadSave(); Draw.watchSave();
    r.key = 'ffffffffffffffff'; Net.syncMe();
    Draw.markDirty(); Draw.writeSave(); Draw.markDirty(); r.last(); r.load(game(5));
    out.other = { writes: r.writes.length, srv: S.srv, coins: S.save.coins, sets }; }
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 경우를 돌린 값."""
    files = {name: f"{name}.js" for name in ("state", "draw", "input", "net", "scenes", "base")}
    files |= {"look": "rules/look.js", "save": "rules/save.js"}
    data = {"urls": {k: (GAME_DIR / path).as_uri() for k, path in files.items()}, "key": KEY}
    got = run_js_json(_RUNNER, what="village server save", stdin=json.dumps(data))
    assert isinstance(got, dict)
    return got


def test_without_the_server_store_the_browser_key_is_written(ran: dict[str, Any]) -> None:
    got = ran["browser"]
    assert got["fresh"] is True and got["gen"] is True
    assert got["sets"] == [f"tbm.save.v2:{KEY}"]
    assert (got["writes"], got["flags"], got["coins"]) == (0, False, 150)


def test_the_server_save_is_read_and_the_browser_key_stays(ran: dict[str, Any]) -> None:
    got = ran["server"]
    assert (got["fresh"], got["coins"], got["start"]) == (False, 777, [False, False])
    assert (got["sets"], got["v2"]) == ([], '{"v":2,"coins":1}')


def test_a_new_day_is_not_a_hand(ran: dict[str, Any]) -> None:
    """날 넘김(시계가 뒤로 간 날 포함)은 바뀐 표시만, 심기 · 꾸미기 · 사기는 손댄 표시도 선다."""
    got = ran["server"]
    assert (got["day"], got["enc"], got["after"]) == ([True, False], True, [False, False])
    assert got["clock"] == [True, False, True]
    for name in ("farmChanged", "houseChanged", "markDirty"):
        assert got[name] == [True, True], name
    assert got["hands"] == [False, True, True, True]
    assert got["days"] == [0, 0, 0, 0]


def test_a_stamp_day_ahead_is_written_back_but_not_as_a_hand(ran: dict[str, Any]) -> None:
    """고친 날은 그 PC 의 판에 남고, 열어만 본 PC 가 다른 PC 의 몫을 덮지 않는다."""
    got = ran["ahead"]
    assert (got["opened"], got["came"]) == ([True, False], [True, False])
    assert got["writes"] == [[4, 0, False], [4, 0, False]]
    assert got["plain"] == [[False, False], 0]


def test_a_refused_write_keeps_the_marks(ran: dict[str, Any]) -> None:
    """닫힌 창에서 손댄 것은 표시가 남아, 다시 열리면 그때 적힌다."""
    assert ran["server"]["shut"] == [True, True]


@pytest.mark.parametrize(("why", "coins"), [("v2", 222), ("v1", 111)])
def test_the_browser_farm_moves_once_as_a_hand(ran: dict[str, Any], why: str, coins: int) -> None:
    got = ran["move"][why]
    assert (got["fresh"], got["start"], got["end"]) == (False, [True, True], [False, False])
    assert got["coins"] == [[coins, True]]
    assert got["same"] is True and got["sets"] == [], "옛 열쇠는 읽기만 한다"


def test_a_new_person_leaves_nothing_until_a_hand(ran: dict[str, Any]) -> None:
    got = ran["fresh"]
    assert (got["fresh"], got["start"], got["before"]) == (True, [False, False], 0)
    assert got["after"] == [True]
    assert len(set(got["looks"])) == 1
    assert got["sets"] == []


def test_the_first_look_comes_from_the_nick_alone(ran: dict[str, Any]) -> None:
    """저장 열쇠에서 지으면 모습이 이웃에게 나가 loginid 를 짐작하게 한다."""
    got = ran["looks"]
    assert got["valid"] is True and got["kinds"] > 100
    assert got["sameName"] == 1
    assert all(count > 1 for count in got["spread"]), "다섯 자리가 모두 별명을 따라 달라진다"


@pytest.mark.parametrize("why", ["v2", "v1"])
def test_a_hidden_browser_farm_is_told_once(ran: dict[str, Any], why: str) -> None:
    got = ran["left"][why]
    assert got["told"] == [
        "저장된 농장을 불러왔어요 — 이 브라우저에 있던 옛 농장은 지우지 않고 남겨 두었어요."
    ]
    assert (got["coins"], got["flags"], got["sets"], got["writes"]) == (777, [False, False], [], 1)


@pytest.mark.parametrize("why", ["none", "again"])
def test_nothing_is_told_without_a_hidden_farm(ran: dict[str, Any], why: str) -> None:
    assert ran["left"][why]["told"] == []


def test_a_page_that_may_come_back_keeps_listening(ran: dict[str, Any]) -> None:
    """듣기를 걷으면 되살아난 게임이 낡은 판으로 서버의 새 판을 덮는다."""
    assert ran["pages"] == {
        "true": {"writes": 1, "coins": 999},
        "false": {"writes": 1, "coins": 10},
    }


def test_a_save_from_elsewhere_replaces_the_running_game(ran: dict[str, Any]) -> None:
    got = ran["load"]
    assert (got["coins"], got["flags"], got["hold"]) == (999, [False, False], None)
    assert got["toasts"] == ["다른 곳에서 이어 한 판을 불러왔어요"]
    assert (got["writes"], got["sets"], got["off"]) == (0, [], [None, None])


def test_a_blocked_browser_store_still_saves_to_the_server(ran: dict[str, Any]) -> None:
    assert ran["blocked"] == {"inv": [{"chair": 1}], "flags": [False, False]}


def test_a_save_over_64kb_is_told_once_and_kept_back(ran: dict[str, Any]) -> None:
    got = ran["big"]
    assert got["big"] == [0, 1, True, True]
    assert got["told"] == [
        "저장할 것이 너무 많아 저장하지 못했어요 — 화면을 닫으면 마지막으로 저장한 데까지만 남아요."
    ]
    assert (got["writes"], got["flags"]) == (1, [False, False])


def test_another_person_never_writes_to_the_bridge(ran: dict[str, Any]) -> None:
    assert ran["other"] == {"writes": 0, "srv": None, "coins": 10, "sets": []}
