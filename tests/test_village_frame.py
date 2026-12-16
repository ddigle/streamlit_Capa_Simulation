# Purpose: 텃밭마을 그리기 한 프레임의 그림(걸친 물건 · 비침 · 그네 · 그림자)과 이름표 자리를 본다.

"""게임 문서의 그리기 돌림(`frontend/village/draw.js`)을 node 에서 프레임마다 그대로 돌리고, 흉내
캔버스가 받은 그림 붙이기(drawImage) · 글 쓰기(fillText)를 읽는다. 물건 · 사람 그림은 점 캔버스
(`test_village_scene_table.py` 의 `CANVAS_JS`)로 실제로 굽고, 땅은 빈 것으로 둔다.

- **걸친 물건**: 카메라를 장면 끝에서 끝까지 옮겨도 그림이 화면에 한 점이라도 걸친 물건은 모두
  그린다(폭이 넓은 그네 틀 · 집이 화면 안에 남은 채 사라지지 않게). 화면에서 멀리 벗어난 것은
  그리지 않는다.
- **비쳐 보임**: 나무 · 가게 · 게시판 · 가로등 뒤에 사람의 얼굴이 들면 그 물건만 정한 진하기
  (`see`)까지 옅어지고, 나가면 되돌아온다. 사람과 곁의 물건은 그대로다.
- **그네 · 표지판**: 자리마다 쇠줄과 앉는 판을 한 번씩 붙이고, 기둥과 자리 밑에 그림자가 있다.
  표지판 글은 그릴 때 쓴다.
- **이름표**: 나란히 앉거나 곁에 서도 이름표끼리 덮지 않게 이웃의 머리 위 글을 올린다. 내
  이름표는 제자리이고, 그네가 흔들려도 올린 만큼은 그대로다. 화면 위 끝이면 옆으로 비키고,
  많이 뭉치면 몇 줄까지만 올린다. 놀이 탁자의 「같이 놀기」 안내 글도 이름을 덮지 않는다.
  물건 대각선 아래 칸에 서면 가까운 쓸 거리 안내(「출하 상자 · Space」)가 내 이름표 위로
  오르고 이웃은 그것도 비킨다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const load = (name) => import(input.game + name);
  const { ART, NET, S, SC, UI, V, holdStage } = await load('state.js');
  const Objects = await load('art/objects.js'), People = await load('art/people.js');
  const { shadowSprite } = await load('art/kit.js');
  const Scenes = await load('scenes.js'), Draw = await load('draw.js');
  const Sit = await load('feats/sit.js'), { seatFoot } = await load('rules/pose.js');
  // 흉내 — 시계 · 화면 조각 · 다음 프레임 청하기. 맑은 낮 12시에 못박는다
  let now = 1000, next = null, calls = [], texts = [];
  Object.defineProperty(globalThis, 'performance', { value: { now: () => now } });
  globalThis.requestAnimationFrame = (f) => { next = f; return 1; };
  globalThis.matchMedia = () => ({ matches: false });
  // 화면 부름은 아무 일도 하지 않는다 — 알림창(그리다 멈춤)만 바로 알린다
  for (const k of Object.keys(UI)) UI[k] = () => false;
  UI.toast = (m) => { throw new Error(m); };
  const { weatherOf, dayNow } = await load('base.js');
  let wall = Date.UTC(2026, 5, 1) + 90000;
  Date.now = () => wall;
  while (weatherOf(dayNow()) !== 'sun') wall += 300000;
  // 받은 그림 · 글을 적는 붓 — 나머지 부름은 아무 일도 하지 않는다
  const brush = {
    globalAlpha: 1,
    drawImage(spr, ...at) { calls.push({ spr, at, alpha: this.globalAlpha }); },
    fillText(text, x, y) { texts.push([text, x, y]); },
    measureText: (text) => ({ width: text.length * 26 }),
    createRadialGradient: () => ({ addColorStop() {} }),
  };
  const ctx = new Proxy(brush, { get: (o, k) => (k in o ? o[k] : () => {}) });
  const stage = { dataset: {}, width: 800, height: 1400 };
  const room = { send() {}, onMessage() {} };
  holdStage(stage, ctx, { width: 200, height: 350 }, ctx, { status: () => '', room });
  Objects.buildArt(); People.buildPeople();
  SC.v = Scenes.buildVillage(); SC.f = Scenes.buildFarm();
  for (const sc of [SC.v, SC.f]) for (const f of [0, 1, 2]) sc.grounds.set(f + ':', {});
  S.save = { look: '00000', farm: { t: [] } }; S.slowT = 1;
  const names = new Map();
  for (const [k, s] of Object.entries(ART)) if (s && s.width) names.set(s, k);
  const nameOf = (o) => names.get(o.spr) || o.kind;
  Object.assign(V, { dpr: 2, cw: 800, ch: 1400, S: 4 });
  const enter = (sc) => {
    S.scene = sc; S.owner = sc === SC.v ? null : S.sid; S.sceneKey = sc === SC.v ? 'v' : 'f:me';
  };
  // 그 발 점에 선 채 한 프레임 — 카메라는 바로 따라와 있다
  const frame = (x, y) => {
    S.me.x = x; S.me.y = y; Draw.snapCamera(); calls = []; texts = []; now += 16;
    if (!next) Draw.startLoops();
    next(now);
    if (S.err) throw new Error('그리다 멈춤');
  };
  const out = {};

  // 걸친 물건 — 400×700 폭에서 가로 · 세로로 훑는다
  const missed = new Map(); let far = 0;
  const sweep = (sc, x, y) => {
    frame(x, y);
    const hit = new Map();
    for (const c of calls) {
      const k = c.at.slice(0, 2).join(); if (!hit.has(k)) hit.set(k, []); hit.get(k).push(c.spr);
    }
    for (const o of sc.objs) {
      const wide = Math.min(o.x + o.spr.width - V.camX, V.camX + V.vw - o.x, o.spr.width);
      const tall = Math.min(o.y + o.spr.height - V.camY, V.camY + V.vh - o.y, o.spr.height);
      const on = (hit.get(o.x + ',' + o.y) || []).includes(o.spr);
      if (wide >= 1 && tall >= 1 && !on) {
        const k = nameOf(o); missed.set(k, Math.max(missed.get(k) || 0, Math.floor(wide)));
      }
      if (on && (wide < -8 || tall < -8)) far++;
    }
  };
  for (const [sc, row, col] of [[SC.v, 30, 20], [SC.f, 9, 12]]) {
    enter(sc);
    for (let x = 8; x < sc.w * 16; x += 3) sweep(sc, x, row * 16 + 11);
    for (let y = 16; y < sc.h * 16; y += 5) sweep(sc, col * 16 + 8, y);
  }
  out.missed = Object.fromEntries(missed); out.far = far;

  // 비쳐 보임 — 그 자리에 선 채 1초 뒤, 멀리 간 1초 뒤의 진하기
  enter(SC.v);
  const me = () => calls.filter((c) => c.spr.width === 24 && c.spr.height === 36);
  out.see = input.behind.map(([name, x, y]) => {
    const settle = (a, b) => { for (let i = 0; i < 60; i++) frame(a, b); };
    settle(x, y);
    const thin = (o) => o.sy > y && Math.abs(o.x + o.spr.width / 2 - x) < 12 && o.y < y - 12;
    const o = SC.v.objs.find((q) => nameOf(q) === name && q.see && thin(q) && q.y > y - 60);
    if (!o) return [name, null];
    const alpha = () => {
      const c = calls.find((q) => q.spr === o.spr && q.at[0] === o.x && q.at[1] === o.y);
      return c ? Math.round(c.alpha * 100) / 100 : null;
    };
    const behind = alpha(), body = me().map((c) => c.alpha);
    const others = calls.filter((c) => c.alpha < 1 && Math.abs(c.at[0] - o.x) > 90).length;
    settle(o.x + o.spr.width / 2, o.sy + 18);
    return [name, { see: o.see, behind, body, others, after: alpha() }];
  });

  // 그네 · 표지판
  frame(24 * 16 + 8, 31 * 16 + 11);
  const swing = SC.v.objs.find((o) => o.kind === 'swing');
  const seats = calls.filter((c) => c.spr === ART.swingSeat);
  out.swing = {
    seats: swing.seats.map((s) => s.px), drawn: seats.map((c) => c.at[4] + ART.swingSeat.width / 2),
    board: seats.map((c) => c.at[5] + c.at[7]), rest: swing.seats.map((s) => s.py + 4),
  };
  const at = (rx, ry) => calls.filter((c) => c.spr === shadowSprite(rx, ry))
    .map((c) => [c.at[0] + rx + 1, c.at[1] + ry + 1]);
  const under = (list) => list.filter(([x, y]) => x > swing.x && x < swing.x + swing.spr.width
    && y > swing.y + swing.spr.height - 14 && y <= swing.y + swing.spr.height);
  out.swing.seat_shadows = under(at(5, 2)).length; out.swing.post_shadows = under(at(4, 1));
  out.swing.box = [swing.x, swing.x + swing.spr.width];
  // 왼쪽 그네에 앉으면 — 그 자리 그림자는 사람 것 하나
  const [a] = swing.seats;
  Object.assign(S.me, { po: 2, seat: a, dir: 0 }); frame(a.x * 16 + 8, a.y * 16 + 15);
  out.swing.seated_shadows = under(at(5, 2)).length;
  Object.assign(S.me, { po: 0, seat: null });
  frame(20 * 16 + 8, 28 * 16 + 11);
  out.sign = texts.filter(([t]) => t === '놀이 마당').length;

  // 이름표 — 글자 하나 26점 · 양옆 10점씩 · 높이 36점(dpr 2). 상자는 [이름, 가운데 x, 가운데 y, 폭]
  S.name = '감자대장';
  let peerScene = 'v';
  const people = (list) => {
    NET.peers.clear();
    for (const [name, x, y, seat] of list) {
      const p = { v: 1, lk: '00000', sc: peerScene, x, y, d: 0, m: 0, fa: '', ho: '' };
      if (seat) Object.assign(p, { po: 2, se: [seat.x, seat.y] });
      const by = 'by-' + name;
      NET.peers.set(name, { peer: name, by, key: by, name, cp: ['play'], rx: x, ry: y, p });
    }
  };
  const tags = () => [...NET.peers.keys(), S.name].map((name) => {
    const [, x, y] = texts.find(([t]) => t === name) || [name, NaN, NaN];
    return [name, x, y, name.length * 26 + 20];
  });
  const covered = (list) => {
    const hit = (a, b) => Math.abs(a[1] - b[1]) < (a[3] + b[3]) / 2 && Math.abs(a[2] - b[2]) < 36;
    const pairs = list.flatMap((a, i) => list.slice(i + 1).map((b) => [a, b]));
    return pairs.filter(([a, b]) => hit(a, b)).map(([a, b]) => a[0] + '/' + b[0]);
  };
  const still = (x, y) => { for (let i = 0; i < 60; i++) frame(x, y); return tags(); };
  const pose = (s) => Object.assign(S.me, { po: s ? 2 : 0, seat: s || null, dir: 0 });
  // 내가 혼자일 때의 내 이름표와, 이웃이 든 뒤의 이름표들
  const beside = (list, x, y) => {
    people([]); const [alone] = still(x, y); people(list); const got = still(x, y);
    return { alone, got, covered: covered(got) };
  };
  const [l, r] = SC.v.seats.filter((s) => s.kind === 'bench' && s.y === 28 && s.x > 22);
  const spot = [24 * 16 + 8, 31 * 16 + 11];
  pose(r); out.bench = beside([['해바라기언덕에사는곰돌이', ...seatFoot(l), l]], ...seatFoot(r));
  // 말풍선도 이름표와 함께 올라간다 — 풍선 글이 이름표 위
  Object.assign([...NET.peers.values()][0], { bubble: { m: '안녕', until: now + 1e6 } });
  frame(...seatFoot(r)); out.bubble = [texts.find(([t]) => t === '안녕')[2], tags()[0][2]];
  pose(null);
  out.pair = beside([['고구마', ...seatFoot(l), l], ['감자지기', ...seatFoot(r), r]], ...spot);
  const apart = [['고구마', spot[0] - 60, spot[1]], ['감자지기', spot[0], spot[1] - 20]];
  out.apart = beside(apart, ...spot);
  out.top = beside([['고구마', spot[0] + 8, 27]], spot[0], 27);
  out.corner = beside([['고구마', 2, 27]], 6, 27);
  const many = Array.from({ length: 20 }, (_, i) => ['이웃' + i, spot[0] + (i % 5), spot[1]]);
  out.crowd = beside(many, ...spot);

  // 놀이 탁자에 마주 앉은 나와 이웃, 그 곁에 선 이웃 — 내 이름표 위에 「같이 놀기」 안내 글이 선다
  const [mine, yours] = SC.v.seats.filter((s) => s.table === 1), [tx, ty] = seatFoot(mine);
  NET.feat = { play: true }; pose(mine);
  const table = beside([['고구마', ...seatFoot(yours), yours], ['감자지기', tx + 6, ty]], tx, ty);
  const hints = texts.filter(([t]) => t === '같이 놀기 · Space');
  const rows = [...table.got, ...hints.map(([t, x, y]) => [t, x, y, t.length * 26 + 20])];
  out.table = { ...table, hints: hints.length, covered: covered(rows) };
  NET.feat = null;

  // 출하 상자 대각선 아래 칸 — 가까운 쓸 거리 안내가 내 이름표를 덮으면 내 이름표 위로
  // 오르고, 곁에 선 이웃은 그 둘을 다 비킨다. 상자 곁(덮지 않는 칸)에서는 안내가 상자 위 제자리다
  enter(SC.f); pose(null); S.name = '감자대장'; peerScene = 'f:me';
  const act = (x, y, list) => {
    const got = beside(list, x * 16 + 8, y * 16 + 11);
    const hint = texts.filter(([t]) => t === '출하 상자 · Space');
    // 상자 위 제자리(글 줄은 상자 가운데보다 dpr 만큼 아래) — 화면 점
    const home = [((9 + 0.5) * 16 - V.camX) * V.S, (6 * 16 - 6 - V.camY) * V.S + V.dpr]
      .map(Math.round);
    return { ...got, home, hints: hint.map(([, hx, hy]) => [Math.round(hx), Math.round(hy)]),
      covered: covered([...got.got,
        ...hint.map(([t, hx, hy]) => [t, hx, hy, t.length * 26 + 20])]) };
  };
  out.act = { diag: act(10, 7, []), side: act(8, 6, []),
    crowd: act(10, 7, [['고구마', 10 * 16 + 14, 7 * 16 + 11]]) };
  enter(SC.v); peerScene = 'v';

  // 나란한 그네 — 한 바퀴 동안 이름표끼리 덮은 때와, 이웃 이름표가 그린 몸에서 떨어진 만큼들
  const [s1, s2] = SC.v.seats.filter((s) => s.kind === 'swing');
  people([['해바라기언덕지기', ...seatFoot(s1), s1]]); S.name = '감자언덕의대장님'; pose(s2);
  still(...seatFoot(s2)); out.swings = { covered: [], off: [] };
  for (let i = 0; i < 24; i++) {
    wall += 100; frame(...seatFoot(s2)); const got = tags();
    const y = Sit.spotsOf(Scenes.everyoneHere())(NET.peers.values().next().value).y;
    out.swings.covered.push(...covered(got));
    out.swings.off.push(Math.round((y - V.camY) * V.S - got[0][2]));
  }
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)
# 물건 이름 · 그 바로 뒤에 선 발 점 [x, y] — 아래가 막혀 더 내려갈 수 없는 줄
BEHIND = [["tree", 40, 400], ["shop", 264, 48], ["board", 384, 96], ["lamp", 216, 112]]


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 프레임을 돌린 값."""
    stdin = json.dumps({"game": GAME_DIR.as_uri() + "/", "behind": BEHIND}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village frame", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_anything_still_on_screen_is_drawn(ran: dict[str, Any]) -> None:
    """물건 이름 → 화면에 남았는데 그리지 않은 폭(점)의 가장 큰 값."""
    assert ran["missed"] == {}
    assert ran["far"] == 0


def test_whatever_hides_a_face_turns_see_through(ran: dict[str, Any]) -> None:
    """뒤에 서면 그 물건이 정한 진하기까지 옅어지고, 앞으로 나오면 되돌아온다."""
    for name, got in ran["see"]:
        assert got, name
        assert got["behind"] == pytest.approx(got["see"], abs=0.02), name
        assert got["see"] < 0.5 and got["after"] == 1, name
        assert got["body"] == [1] and got["others"] == 0, name


def test_swings_and_the_sign_are_drawn_whole(ran: dict[str, Any]) -> None:
    """그네는 자리마다 쇠줄 · 앉는 판 한 벌(쉬는 줄에서 4점 안), 표지판은 글이 있다."""
    swing = ran["swing"]
    assert swing["drawn"] == swing["seats"] and len(swing["seats"]) == 2
    pairs = zip(swing["board"], swing["rest"], strict=True)
    assert all(abs(low - rest) <= 4 for low, rest in pairs)
    assert ran["sign"] == 1


def test_a_swing_stands_on_its_shadow(ran: dict[str, Any]) -> None:
    """빈 그네 자리 밑마다 사람 것과 같은 그림자(앉으면 사람 것 하나로), 양 끝 기둥 밑에 작은
    그림자가 있다."""
    swing = ran["swing"]
    assert swing["seat_shadows"] == swing["seated_shadows"] == 2
    left, right = swing["box"]
    xs = sorted(x for x, _ in swing["post_shadows"])
    assert len(xs) == 4
    assert all(x - left < 14 for x in xs[:2]) and all(right - x < 14 for x in xs[2:])


def _rise(got: dict[str, Any], name: str) -> float:
    """내 이름표 줄에서 그 이웃의 이름표가 올라간 만큼(화면 점 — 한 줄은 36)."""
    return float(got["alone"][2] - next(row[2] for row in got["got"] if row[0] == name))


@pytest.mark.parametrize("case", ["bench", "pair", "apart", "top", "corner"])
def test_name_tags_side_by_side_do_not_cover_each_other(ran: dict[str, Any], case: str) -> None:
    """나란히 앉은 이웃과 나 · 이웃 둘 · 화면 위 끝과 구석에 선 둘의 이름표가 서로를 덮지
    않고, 내 이름표는 혼자일 때 그 자리다."""
    got = ran[case]
    assert got["covered"] == []
    assert got["got"][-1] == got["alone"]


def test_the_play_hint_does_not_cover_a_name(ran: dict[str, Any]) -> None:
    """놀이 탁자에 마주 앉아 있을 때 곁에 선 이웃의 이름표는 내 이름표와 그 위 안내 글을 다 비켜
    올라가고, 내 이름표는 제자리다."""
    got = ran["table"]
    assert got["hints"] == 1
    assert got["covered"] == []
    assert got["got"][-1] == got["alone"]


def test_a_tag_rises_only_when_it_must(ran: dict[str, Any]) -> None:
    """겹친 이웃만 한 줄 남짓 올라가고(말풍선은 그 위), 안 겹치면 그대로다."""
    assert 36 <= _rise(ran["bench"], "해바라기언덕에사는곰돌이") <= 44
    text, tag = ran["bubble"]
    assert text < tag - 36
    rows = {row[0]: row[2] for row in ran["pair"]["got"]}
    assert rows["고구마"] != rows["감자지기"]
    assert _rise(ran["apart"], "고구마") == 0


def test_a_crowd_does_not_pile_names_up_the_sky(ran: dict[str, Any]) -> None:
    """한곳에 스물이 뭉치면 몇 줄까지만 올리고 나머지는 제 높이, 화면 위 끝에서도 제 높이다."""
    crowd = ran["crowd"]
    rises = [_rise(crowd, row[0]) for row in crowd["got"][:-1]]
    assert 0 < max(rises) <= 4 * 40 and min(rises) == 0
    assert crowd["got"][-1] == crowd["alone"]
    assert _rise(ran["top"], "고구마") == 0


def test_the_act_hint_does_not_cover_my_name(ran: dict[str, Any]) -> None:
    """출하 상자 대각선 아래 칸에 서면 「출하 상자 · Space」 안내가 내 이름표 위로 올라
    둘 다 보이고, 곁에 선 이웃의 이름표는 그 둘을 다 비킨다. 내 이름표는 제자리다. 상자 곁에
    서서 안 덮으면 안내는 상자 위 제자리다."""
    act = ran["act"]
    assert [row[0] for row in act["crowd"]["got"]] == ["고구마", "감자대장"]
    for case in ("diag", "side", "crowd"):
        assert len(act[case]["hints"]) == 1, case
        assert act[case]["covered"] == [], case
        assert act[case]["got"][-1] == act[case]["alone"], case
    diag, side = act["diag"], act["side"]
    assert diag["hints"][0][0] == diag["home"][0], "가로는 상자 가운데 그대로"
    assert diag["hints"][0][1] <= diag["alone"][2] - 36, "내 이름표보다 한 줄 넘게 위"
    assert side["hints"][0] == side["home"], "안 덮으면 상자 위 제자리"


def test_tags_on_swinging_swings_keep_their_height(ran: dict[str, Any]) -> None:
    """나란한 두 그네가 엇갈려 흔들리는 한 바퀴 동안 이름표끼리 덮지 않고, 몸에서 떨어진 높이도
    바뀌지 않는다(올랐다 내렸다 하지 않음)."""
    assert ran["swings"]["covered"] == []
    assert max(ran["swings"]["off"]) - min(ran["swings"]["off"]) <= 4
