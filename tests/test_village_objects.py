# Purpose: 텃밭마을 물건 동작 표(쓸 거리 · 움직이는 그림)와 화단 쓰기 · 흔들리는 그네 자리를 본다.

"""게임 문서의 물건 동작 표(`frontend/village/draw.js` 의 `ACT_KINDS`)와 그 표를 부르는
`scenes.js` 의 `openAct`, 그네가 흔들린 만큼 옮긴 사람 자리(`feats/sit.js` 의 `spotsOf`)를 node
에서 그대로 들여 본다. 부모 다리 · 시계 · 움직임 줄임 설정은 흉내 내고, 캔버스는 쓰지 않는다.

- **쓸 거리**: 가게 · 게시판 · 출하 상자는 제 창 하나만 열고, 우편함은 내 것이면 내 농장으로 ·
  남의 것이면 그 농장 구경으로 간다. 지은 장면의 쓸 거리 갈래는 모두 표에 `open` 이 있다.
- **화단**: 꽃잎 여섯이 날리고 내 감정 「좋아요」 가 presence 로 나간다(이웃에게 보임). 쓴 뒤
  1.5초 안에 또 쓰면 아무 일도 없다.
- **Space 의 차례**: 게시판과 긴 의자 사이에 서면 안내 글대로 게시판이 열린다.
- **그네**: 앉은 사람의 그리는 점은 시계대로 앞뒤로 움직이고, 쉬는 발 줄(`y0`) · 내 자리 · 보낸
  칸은 그대로다. 움직임을 줄인 브라우저에서는 흔들리지 않는다.

두 창에서 실제로 그린 것까지 보는 것은 저장소 밖 하네스(`yard.py`)가 한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
# 그네 한 바퀴(ms) 안에서 보는 때 — 쉬는 자리 · 앞 끝 · 뒤 끝
TIMES = [0, 600, 1800]

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { ART, S, SC, UI, NET, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Draw = await import(input.urls.draw);
  const Net = await import(input.urls.net);
  const Sit = await import(input.urls.sit);
  const Input = await import(input.urls.input);
  const H = await import(input.urls.house);
  const F = await import(input.urls.farm);
  const quiet = ['sit', 'net', 'people', 'where', 'sys', 'log', 'deco', 'hud', 'hotbar'];
  for (const k of quiet) UI[k] = () => {};
  // 여기서 보지 않는 화면 부름은 아무 일도 하지 않는다
  Object.setPrototypeOf(UI, new Proxy({}, { get: () => () => {} }));
  UI.modalOpen = () => false;
  let used = [], now = 0, wall = 0, reduce = false, cb = null, room = {};
  for (const k of ['shop', 'board', 'bin']) UI[k] = (...a) => { used.push([k, a.length]); };
  UI.toast = (m) => { used.push(['toast', m]); };
  // 시계 · 움직임 줄임 · 화면 조각(장면을 옮길 때의 가림 막) 흉내
  const el = { hidden: true, classList: { add() {}, remove() {}, toggle() {} }, style: {} };
  globalThis.document = { querySelector: () => el, querySelectorAll: () => [] };
  Object.defineProperty(globalThis, 'performance', { value: { now: () => now } });
  Date.now = () => wall; globalThis.requestAnimationFrame = () => 0;
  globalThis.matchMedia = (q) => ({ matches: q.includes('reduced-motion') && reduce });
  const put = (patch) => { for (const [k, v] of Object.entries(patch)) room[k] = v; };
  holdStage({ addEventListener() {} }, null, null, null, {
    me: () => ({ peer: 'p-me', by: 'by-me', name: '나', sid: 1 }),
    room: { presence: put, onPeers: (f) => { cb = f; }, onConnection: (f) => { f(true); } },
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
  const things = new Set([...SC.v.objs, ...SC.f.objs].map((o) => o.kind).filter(Boolean));
  out.no_draw = [...things].filter((k) => !(table[k] && table[k].draw)).sort();

  // 게시판과 그 아래 긴 의자 사이 — 의자를 보고 Space
  village();
  const down = [];
  globalThis.addEventListener = (type, f) => { if (type === 'keydown') down.push(f); };
  globalThis.ResizeObserver = class { observe() {} };
  Input.bindInput();
  const space = (x, y, dir) => {
    Object.assign(S.me, { x: x * 16 + 8, y: y * 16 + 11, dir, po: 0, seat: null });
    used = []; const said = Scenes.nearestAct(), front = y + (dir ? -1 : 1);
    down[0]({ code: 'Space', key: ' ', repeat: false, preventDefault() {} });
    const sat = S.me.seat && [S.me.seat.x, S.me.seat.y];
    return { used, says: said && said.act.kind, seat_ahead: !!Sit.seatAt(x, front), sat };
  };
  out.between = [23, 24].map((x) => space(x, 8, 0));
  out.below = space(24, 10, 1);

  // 화단 — 쓴 때(ms)마다 그때까지의 감정 번호 · 꽃잎 수
  village();
  const bed = act(SC.v, 'bed');
  const use = (t) => {
    now = t; S.fx.length = 0; NET.lastSendT = -1e9;
    Scenes.openAct(bed);
    return { i: S.emoId, petals: S.fx.length, sent: room.em || null };
  };
  const first = S.emoId;
  out.bed = bed && [10000, 10400, 11499, 11500].map((t) => {
    const r = use(t); return { ...r, i: r.i - first };
  });

  // 그네 — 이웃과 내가 나란히 앉아 있을 때 시각마다의 그리는 점
  village();
  const seats = SC.v.seats.filter((s) => s.kind === 'swing');
  out.swing = seats.length === 2 && (() => {
    const [a, b] = seats, foot = [a.x * 16 + 8, a.y * 16 + 15];
    const presence = { v: 1, sc: 'v', x: foot[0], y: foot[1], d: 0, m: 0, fa: '', ho: '' };
    const sat = { ...presence, po: 2, se: [a.x, a.y] };
    const peer = { peer: 'p-ann', by: 'by-ann', name: '앤', sid: -1, presence: sat };
    cb({ joined: [peer], updated: [], left: [] });
    Sit.sitSeat(b);
    const mine = [S.me.x, S.me.y];
    const read = () => input.times.map((t) => {
      wall = 2400 * 1000 + t; now += 500; NET.lastSendT = -1e9; Net.netTick();
      const people = Scenes.everyoneHere(), at = Sit.spotsOf(people);
      const p = at(people[0]), q = at(null);
      return [p.y - p.y0, q.y - q.y0, p.y0 - foot[1]];
    });
    const moved = read(); reduce = true; const still = read(); reduce = false;
    return {
      moved, still,
      kept: mine[0] === S.me.x && mine[1] === S.me.y,
      room: [room.x, room.y, room.po, room.se], me: [b.x * 16 + 8, b.y * 16 + 15, 2, [b.x, b.y]],
    };
  })();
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
    files |= {"sit": "feats/sit.js", "house": "rules/house.js", "farm": "rules/farm.js"}
    files["input"] = "input.js"
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    stdin = json.dumps({"urls": urls, "times": TIMES}, ensure_ascii=False)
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
    물건이 있다. 거꾸로 갈래를 단 물건은 구운 그림만 그리는 나무 · 집을 빼고 모두 `draw` 가 있다
    (그네의 줄 · 표지판의 글이 빠지지 않게)."""
    assert ran["no_open"] == []
    assert ran["no_thing"] == []
    assert ran["no_draw"] == ["house", "tree"]


def test_the_board_comes_before_the_bench_below_it(ran: dict[str, Any]) -> None:
    """Space 는 쓸 거리가 자리보다 먼저다 — 게시판과 그 아래 긴 의자 사이에서는 의자를 보고 있어도
    안내 글대로 게시판이 열리고, 의자 아래쪽에서는 앉는다."""
    board = {"used": [["board", 0]], "says": "board", "seat_ahead": True, "sat": None}
    assert ran["between"] == [board, board]
    assert ran["below"] == {"used": [], "says": None, "seat_ahead": True, "sat": [24, 9]}


def test_a_flower_bed_sends_a_like(ran: dict[str, Any]) -> None:
    """화단 — 꽃잎 여섯 · 「좋아요」 하나가 나가고, 쓴 뒤 1.5초 안에는 또 써도 그대로다."""
    first, soon, almost, later = ran["bed"]
    assert (first["i"], first["petals"], first["sent"]["k"]) == (1, 6, "heart")
    for again in (soon, almost):
        assert (again["i"], again["petals"]) == (1, 0)
        assert again["sent"]["i"] == first["sent"]["i"]
    assert (later["i"], later["petals"]) == (2, 6)
    assert later["sent"]["i"] == first["sent"]["i"] + 1


def test_a_swinging_person_moves_only_on_screen(ran: dict[str, Any]) -> None:
    """나란한 두 그네에 앉은 이웃 · 나 — 그리는 점만 앞뒤로 4점씩 반대로 움직이고, 쉬는 발 줄 ·
    내 자리 · 보낸 칸은 그대로다. 움직임을 줄이면 흔들리지 않는다."""
    swing = ran["swing"]
    assert [row[2] for row in swing["moved"]] == [0, 0, 0]
    rest, front, back = [row[:2] for row in swing["moved"]]
    assert rest == [0, 0]
    assert sorted(front) == [-4, 4] and back == [-front[0], -front[1]]
    assert swing["still"] == [[0, 0, 0]] * len(TIMES)
    assert swing["kept"]
    assert swing["room"] == swing["me"]
