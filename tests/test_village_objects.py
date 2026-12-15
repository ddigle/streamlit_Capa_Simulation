# Purpose: 텃밭마을 물건 동작 표(쓸 거리 · 움직이는 그림)를 본다.

"""게임 문서의 물건 동작 표(`frontend/village/draw.js` 의 `ACT_KINDS`)와 그 표를 부르는
`scenes.js` 의 `openAct` 를 node 에서 그대로 들여 본다. 부모 다리는 흉내 내고, 캔버스는 쓰지
않는다.

- **쓸 거리**: 가게 · 게시판 · 출하 상자는 제 창 하나만 열고, 우편함은 내 것이면 내 농장으로 ·
  남의 것이면 그 농장 구경으로 간다. 지은 장면의 쓸 거리 갈래는 모두 표에 `open` 이 있다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { ART, S, SC, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Draw = await import(input.urls.draw);
  const Net = await import(input.urls.net);
  const H = await import(input.urls.house);
  const F = await import(input.urls.farm);
  const quiet = ['sit', 'net', 'people', 'where', 'sys', 'log', 'deco', 'hud', 'hotbar'];
  for (const k of quiet) UI[k] = () => {};
  UI.modalOpen = () => false;
  let used = [];
  for (const k of ['shop', 'board', 'bin']) UI[k] = (...a) => { used.push([k, a.length]); };
  UI.toast = (m) => { used.push(['toast', m]); };
  // 화면 조각(장면을 옮길 때의 가림 막) 흉내
  const el = { hidden: true, classList: { add() {}, remove() {}, toggle() {} }, style: {} };
  globalThis.document = { querySelector: () => el, querySelectorAll: () => [] };
  globalThis.requestAnimationFrame = () => 0;
  holdStage(null, null, null, null, {
    me: () => ({ peer: 'p-me', by: 'by-me', name: '나', sid: 1 }),
    room: { presence: () => {}, onPeers: () => {}, onConnection: (f) => { f(true); } },
    onHidden: () => {},
  });
  ART.tree = [null, null, null];
  SC.v = Scenes.buildVillage(); SC.f = Scenes.buildFarm(); SC.h = Scenes.buildHouse();
  S.save = { look: '00000', house: H.defaultHouse(), farm: { t: F.decFarm('') || [] } };
  Net.netInit();
  const village = () => {
    S.scene = SC.v; S.owner = null; S.sceneKey = 'v'; S.houseSolid = new Set();
    Object.assign(S.me, { x: 20 * 16 + 8, y: 17 * 16 + 11, po: 0, seat: null, path: null });
  };
  const open = (a) => { used = []; Scenes.openAct(a); return used; };
  const act = (sc, kind) => sc.acts.find((a) => a.kind === kind);
  const out = {};

  village();
  out.shop = open(act(SC.v, 'shop')); out.board = open(act(SC.v, 'board'));
  out.bin = open(act(SC.f, 'bin'));
  const mail = (sid, label) => ({ kind: 'mail', x: 9, y: 19, w: 1, h: 1, mb: { sid, label } });
  out.mail_other = { used: open(mail('by-host', '주인')), at: S.sceneKey };
  out.mail_mine = { used: open(mail(S.sid, '나')), at: S.sceneKey };
  const table = Draw.ACT_KINDS || {};
  const kinds = new Set([...SC.v.acts, ...SC.f.acts].map((a) => a.kind).concat('mail'));
  out.no_open = [...kinds].filter((k) => !(table[k] && table[k].open));
  const spare = (k) => ![SC.v, SC.f].some((sc) => sc.objs.some((o) => o.kind === k));
  out.no_thing = Object.keys(table).filter((k) => table[k].draw && spare(k));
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
    files = {"state": "state.js", "scenes": "scenes.js", "draw": "draw.js", "net": "net.js"}
    files |= {"house": "rules/house.js", "farm": "rules/farm.js"}
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    stdin = json.dumps({"urls": urls}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village objects", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_shop_board_and_bin_open_their_own_window(ran: dict[str, Any]) -> None:
    """가게 · 게시판 · 출하 상자 — 제 창을 인자 없이 한 번만 연다."""
    assert ran["shop"] == [["shop", 0]]
    assert ran["board"] == [["board", 0]]
    assert ran["bin"] == [["bin", 0]]


def test_a_mailbox_leads_to_its_farm(ran: dict[str, Any]) -> None:
    """내 우편함은 내 농장으로, 남의 우편함은 그 농장 구경으로(모습을 아직 못 받았으면 알리고
    마을에 남는다)."""
    assert ran["mail_mine"] == {"used": [], "at": "f:by-me"}
    ((kind, line),) = ran["mail_other"]["used"]
    assert kind == "toast" and "농장" in line
    assert ran["mail_other"]["at"] == "v"


def test_the_table_matches_the_scenes(ran: dict[str, Any]) -> None:
    """지은 장면의 쓸 거리 갈래는 모두 표에 `open` 이 있고, `draw` 를 둔 갈래는 장면에 그
    물건이 있다."""
    assert ran["no_open"] == []
    assert ran["no_thing"] == []
