# Purpose: 텃밭마을이 다시 이어질 때 옛 자리 · 구경하던 곳의 주인과 이름 · 판 알림을 본다.

"""게임 문서의 통로(`frontend/village/net.js` 의 `onConnection`)를 node 에서 그대로 들여, 부모
다리를 흉내 내 이웃을 먼저 넣고 이어짐을 나중에 알린다 — 실제 통로(`transport.ts`)가 다시 붙을 때와
같은 차례다. 캔버스 · DOM 은 쓰지 않는다.

- **옛 자리**: 다른 화면에 다녀오거나 끊겼다 붙은 사람의 자리는 그사이 비어 있던 것이다. 이웃이
  거기 앉아 보이면 같은 자리 다툼의 hash 를 보지 않고 돌아온 쪽이 일어서고, 아무도 없으면 앉은 채
  그 자리를 다시 보낸다.
- **구경하던 집 주인**: 주인이 떠난 뒤 같은 아이디로 온 사람은 서버가 다시 떠 사람 열쇠가 모두
  바뀌었을 때만 그 주인이다. 떠난 것을 안 때부터 15초 안이면 잇는다 — 서버가 얼마나 오래
  내려가 있었는지는 세지 않는다. 같은 서버면 아이디를 이어 가진 남이라 잇지 않는다.
- **마을로 돌아오기**: 구경하던 곳의 주인이 5초 넘게 안 보이면 마을로 돌아온다. 서버가 다시 떠
  주인이 나보다 늦게 붙는 중이면 위의 15초까지 그 자리에 머문다. 그사이 다른 이웃의 농장으로
  옮겼으면 앞 주인이 붙어도 옮긴 그대로다.
- **구경하던 곳의 이름**: 서버가 다시 떠 주인이 나보다 늦게 돌아와도(사람 열쇠는 바뀜) 장소 판에 그
  사람 이름이 다시 선다 — 주인의 상태가 이어짐과 함께 오든 조금 늦게 오든 같다.
- **판 알림**: 결과물 게임인데 바깥 틀이 이름표(`features`)나 한 사람에게 보내기(`room.send`)를
  모르는 옛 판이거나(탭을 연 뒤 배포됨) 허브가 아는 게임 파일이 다르면 새로 고치라고 한 번만
  알린다. 새 판 · 되돌린 판을 가리지 않는다.

실제 서버 · 옛 결과물 탭으로 보는 것은 저장소 밖 E2E(`sit_mix.py` · `caps_mix.py`)가 한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

BENCH = [15, 14]
BENCH_STAND = [15, 15]
BUILD = "village-AAAA1111.js"
SAME = {"delta": True, "dm": False, "play": False, "build": BUILD}

# 판 알림 — [게임 파일 이름(개발 문서는 없음), 다리가 낸 이름표, 한 사람에게 보낼 줄 아나, 알림
# 수]. 이름표 false 는 `features` 가 없는 바깥 틀이다
NOTICES: dict[str, list[Any]] = {
    "same": [BUILD, SAME, True, 0],
    "other-hub-build": [BUILD, {**SAME, "build": "village-BBBB2222.js"}, True, 1],
    "old-hub": [BUILD, {**SAME, "delta": False, "build": None}, True, 0],
    "frame-without-features": [BUILD, False, False, 1],
    "frame-without-send": [BUILD, SAME, False, 1],
    "dev-document": [None, False, False, 0],
}

# 구경하던 집 주인(감자)이 떠난 뒤 온 사람 — [끊겨 있던 ms(0 은 끊기지 않음), 서버가 다시 떴나,
# 떠난 것을 안 뒤 지난 ms(0 은 같은 묶음), 온 아이디, 잇나]
OWNERS: dict[str, list[Any]] = {
    "restart": [3_000, True, 0, "감자", True],
    "long-restart": [25_000, True, 0, "감자", True],
    "long-restart-owner-after-me": [25_000, True, 10_000, "감자", True],
    "restart-owner-late": [3_000, True, 15_100, "감자", False],
    "restart-other-name": [3_000, True, 0, "무", False],
    "same-hub-watching": [0, False, 3_000, "감자", False],
    "same-hub-came-back": [3_000, False, 0, "감자", False],
}

# 구경하던 농장에서 주인이 안 보일 때 — [서버가 다시 떴나, 주인이 돌아온 때(떠난 것을 안 뒤 ms,
# None 은 안 옴), 마을로 돌아오는 때(ms, None 은 머묾)]. 느린 돌림이 0.5초마다라 그만큼 늦을 수 있다
STAYS: dict[str, list[Any]] = {
    "restart-owner-back": [True, 10_000, None],
    "restart-owner-gone": [True, None, 15_000],
    "same-hub-owner-gone": [False, None, 5_000],
}

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let ahead = 0; const real = performance.now.bind(performance);
performance.now = () => real() + ahead;
async function main() {
  const { ART, S, SC, NET, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Net = await import(input.urls.net);
  const Sit = await import(input.urls.sit);
  const P = await import(input.urls.pose);
  const Draw = await import(input.urls.draw);
  const Base = await import(input.urls.base);
  const quiet = ['sit', 'net', 'people', 'where', 'log', 'deco', 'hud', 'hotbar'];
  for (const k of quiet) UI[k] = () => {};
  let told = [], toasts = [], sent = [], onPeers = null, onConnection = null;
  UI.sys = (m) => told.push(m); UI.toast = (m) => toasts.push(m);
  const me = { peer: 'p-me', by: 'by-me', name: '나', sid: 1 };
  const bridge = (features, sends) => ({
    me: () => me,
    room: {
      presence: (patch) => sent.push(patch),
      onPeers: (f) => { onPeers = f; }, onConnection: (f) => { onConnection = f; },
      ...(sends ? { send: () => null, onMessage: () => () => {}, prefs: () => {} } : {}),
    },
    onHidden: () => {},
    ...(features ? { features: () => features } : {}),
  });
  const hold = (features, sends) => {
    holdStage(null, null, null, null, bridge(features, sends)); Net.netInit();
  };
  ART.tree = [null, null, null]; SC.v = Scenes.buildVillage(); S.scene = SC.v; S.sceneKey = 'v';
  S.save = { look: '00000' };

  // 옛 자리 — hash 로 내가 이기는 이웃과 지는 이웃을 하나씩 고른다
  hold(input.same, true);
  const seat = Sit.seatAt(...input.bench), key = P.seatKey(...input.bench), by = {};
  for (let i = 0; !by.wins || !by.loses; i++) {
    const id = 'by-' + i; by[P.seatWinner(key, ['by-me', id]) === 'by-me' ? 'wins' : 'loses'] = id;
  }
  const back = (who) => {
    const [x, y] = P.seatFoot(seat);
    onConnection(true);
    Object.assign(S.me, { x: 0, y: 0, po: 0, seat: null }); Sit.sitSeat(seat);
    onConnection(false);
    sent = []; toasts = [];
    const presence = { v: 1, lk: '00000', sc: 'v', x, y, d: 0, m: 0, fa: '', ho: '' };
    const seated = { ...presence, po: 2, se: input.bench };
    const peer = { peer: 'p-' + who, by: who, name: '이웃', sid: 2, presence: seated };
    if (who) onPeers({ joined: [peer], updated: [], left: [] });
    onConnection(true);
    const got = { po: S.me.po, tile: Scenes.meTile(), toasts, first: sent[0] };
    if (who) onPeers({ joined: [], updated: [], left: [peer] });
    return got;
  };
  const out = { seat: { wins: back(by.wins), loses: back(by.loses), nobody: back(null) } };

  // 구경하던 집 주인 — 경우마다 누구 집에 서 있나. 통로는 다시 이어질 때 사람들을 먼저, 이어짐을
  // 나중에 알린다
  const still = { v: 1, lk: '00000', sc: 'v', x: 1, y: 1, d: 0, m: 0, fa: '', ho: '' };
  const guest = (by, name) => ({ peer: 'p-' + by, by, name, sid: 3, presence: still });
  out.owner = {};
  for (const [why, [cut, restart, late, name]] of Object.entries(input.owners)) {
    me.by = 'by-me'; onConnection(true); const host = guest('host-1', '감자');
    onPeers({ joined: [host], updated: [], left: [] }); S.owner = 'host-1'; S.sceneKey = 'h:host-1';
    if (cut) onConnection(false); else onPeers({ joined: [], updated: [], left: [host] });
    ahead += cut; if (restart) me.by = 'by-me-2';
    const next = guest('host-2', name), left = cut ? [host] : [];
    if (late && cut) { onPeers({ joined: [], updated: [], left }); onConnection(true); }
    ahead += late;
    onPeers({ joined: [next], updated: [], left: late ? [] : left });
    if (cut && !late) onConnection(true);
    out.owner[why] = [S.owner, S.sceneKey];
    onPeers({ joined: [], updated: [], left: [next] }); S.owner = null; S.sceneKey = 'v';
  }
  me.by = 'by-me';

  // 서버가 다시 떠(내 열쇠도 바뀜) 구경하던 농장의 주인이 늦게 돌아옴 — [돌아온 때 상태가 있나,
  // 없다가 오나]마다 장소 판 글들
  const owner = (n, presence) => (
    { peer: 'p-owner' + n, by: 'by-owner' + n, name: '주인님', sid: 3, presence });
  const home = { v: 1, lk: '00000', sc: 'v', x: 100, y: 100, d: 0, m: 0, fa: '', ho: '' };
  out.places = ['together', 'later'].map((when, i) => {
    let label = []; UI.where = () => label.push(Scenes.sceneLabelOf(S.sceneKey));
    const gone = owner(i + 'a', home), come = owner(i + 'b', when === 'later' ? null : home);
    me.by = 'by-me'; onConnection(true); onPeers({ joined: [gone], updated: [], left: [] });
    Object.assign(S, { scene: SC.f, owner: gone.by, sceneKey: 'f:' + gone.by });
    label = []; UI.where(); onConnection(false); onPeers({ joined: [], updated: [], left: [gone] });
    me.by = 'by-me-2'; onConnection(true); onPeers({ joined: [come], updated: [], left: [] });
    if (when === 'later') onPeers({ joined: [], updated: [{ ...come, presence: home }], left: [] });
    onPeers({ joined: [], updated: [], left: [come] });
    return [when, S.owner === come.by, label[0], label[label.length - 1]];
  });
  me.by = 'by-me'; UI.where = () => {};
  Object.assign(S, { scene: SC.v, owner: null, sceneKey: 'v' });

  // 구경하는 동안의 느린 돌림(draw.js 의 slowTick)을 0.5초씩 — 주인이 늦게 오거나 안 온다. 화면
  // 글 · 1:1 · 놀이는 이 시험 밖이라 자리 재기에 쓰는 빈 칸만 흉내 낸다
  const blank = {
    hidden: true, dataset: {}, style: { setProperty() {} }, classList: { add() {}, remove() {} },
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0, height: 0 }),
  };
  globalThis.document = { querySelector: () => blank };
  globalThis.requestAnimationFrame = () => 1;
  globalThis.matchMedia = () => ({ matches: false });
  let beat = null; const every = globalThis.setInterval;
  holdStage(blank, null, null, null, bridge(input.same, true));
  UI.peopleTick = () => {}; UI.playBusy = () => false;
  S.save.farm = { day: Base.dayNow(), t: [] };
  globalThis.setInterval = (f) => { beat = f; return 1; }; Draw.startLoops();
  globalThis.setInterval = every;
  out.stays = {};
  for (const [why, [restart, at]] of Object.entries(input.stays)) {
    const gone = owner(why + 'a', home), come = owner(why + 'b', home);
    me.by = 'by-me'; onConnection(true); onPeers({ joined: [gone], updated: [], left: [] });
    Object.assign(S, { scene: SC.f, owner: gone.by, sceneKey: 'f:' + gone.by, ownerGone: 0 });
    toasts = []; beat(); onConnection(false); ahead += 41_000; beat();
    onPeers({ joined: [], updated: [], left: [gone] }); if (restart) me.by = 'by-me-2';
    onConnection(true); let left = null;
    for (let t = 0; t <= 20_000; t += 500) {
      if (t === at) onPeers({ joined: [come], updated: [], left: [] });
      beat(); if (left === null && S.sceneKey === 'v') left = t;
      ahead += 500;
    }
    out.stays[why] = [left, S.sceneKey === 'f:' + come.by, toasts];
    onPeers({ joined: [], updated: [], left: [come] });
    Object.assign(S, { scene: SC.v, owner: null, sceneKey: 'v' });
  }
  // 앞 주인을 기다리다 다른 이웃의 농장으로 옮긴 뒤에 앞 주인이 붙음
  me.by = 'by-me'; onConnection(true);
  const first = owner('-first', home), again = owner('-again', home);
  const other = { ...owner('-other', home), name: '무' };
  onPeers({ joined: [first], updated: [], left: [] });
  Object.assign(S, { scene: SC.f, owner: first.by, sceneKey: 'f:' + first.by });
  onConnection(false); onPeers({ joined: [other], updated: [], left: [first] });
  me.by = 'by-me-2'; onConnection(true);
  Object.assign(S, { owner: other.by, sceneKey: 'f:' + other.by });
  onPeers({ joined: [again], updated: [], left: [] });
  out.moved = [S.owner, S.sceneKey];
  onPeers({ joined: [], updated: [], left: [again, other] });
  Object.assign(S, { scene: SC.v, owner: null, sceneKey: 'v' }); me.by = 'by-me';

  // 판 알림 — 이어질 때마다 보되 한 번만
  out.notices = {};
  for (const [why, [build, features, sends]] of Object.entries(input.notices)) {
    hold(features, sends); NET.build = build; NET.newTold = false; told = []; toasts = [];
    onConnection(true); onConnection(false); onConnection(true);
    out.notices[why] = { told, toasts };
  }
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
    files = {"state": "state.js", "scenes": "scenes.js", "net": "net.js"}
    files |= {"sit": "feats/sit.js", "pose": "rules/pose.js", "draw": "draw.js", "base": "base.js"}
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    data = {"urls": urls, "bench": BENCH, "same": SAME, "notices": NOTICES}
    data["owners"] = {why: row[:4] for why, row in OWNERS.items()}
    data["stays"] = {why: row[:2] for why, row in STAYS.items()}
    got = run_js_json(_RUNNER, what="village back on", stdin=json.dumps(data, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


@pytest.mark.parametrize("who", ["wins", "loses"])
def test_the_one_who_comes_back_gives_the_seat(ran: dict[str, Any], who: str) -> None:
    """다녀온 사이 이웃이 앉은 자리면 hash 로 이기든 지든 돌아온 내가 일어설 칸에 서고 알림이 뜬다
    — 처음 보내는 상태부터 앉음이 없다."""
    got = ran["seat"][who]
    assert (got["po"], got["tile"]) == (0, BENCH_STAND)
    assert got["toasts"] == ["먼저 앉은 사람이 있어요"]
    assert (got["first"]["po"], got["first"]["se"]) == (None, None)


def test_a_seat_nobody_took_is_kept(ran: dict[str, Any]) -> None:
    """그 자리에 아무도 없으면 앉은 채이고 자리 칸을 다시 보낸다."""
    got = ran["seat"]["nobody"]
    assert (got["po"], got["tile"], got["toasts"]) == (2, BENCH, [])
    assert (got["first"]["po"], got["first"]["se"]) == (2, BENCH)


@pytest.mark.parametrize("why", OWNERS)
def test_only_a_restarted_hub_hands_the_visit_to_the_same_name(
    ran: dict[str, Any], why: str
) -> None:
    """구경하던 사람이 남의 집을 그 주인 집으로 알고 서 있지 않는다 — 열쇠가 모두 바뀐 때에만
    아이디로 잇는다."""
    key = "host-2" if OWNERS[why][4] else "host-1"
    assert ran["owner"][why] == [key, f"h:{key}"]


@pytest.mark.parametrize("why", STAYS)
def test_the_visit_waits_for_a_late_owner_after_a_restart(ran: dict[str, Any], why: str) -> None:
    """서버가 다시 뜬 뒤 10초 만에 주인이 붙어도 그 농장에 머물고, 영영 안 오면 15초 뒤 마을이다.
    같은 서버에서 떠난 주인은 5초만 기다린다."""
    want = STAYS[why][2]
    left, with_owner, told = ran["stays"][why]
    if want is None:
        assert (left, with_owner, told) == (None, True, [])
        return
    assert left is not None and want <= left <= want + 500
    assert (with_owner, told) == (False, ["이웃이 나가서 마을로 돌아왔어요"])


def test_another_visit_is_not_handed_to_the_first_owner(ran: dict[str, Any]) -> None:
    """앞 주인을 기다리다 다른 이웃의 농장으로 옮겼으면, 앞 주인이 붙어도 그 이웃의 농장이다."""
    assert ran["moved"] == ["by-owner-other", "f:by-owner-other"]


def test_the_place_gets_its_owner_name_back(ran: dict[str, Any]) -> None:
    """구경하던 농장 주인이 나보다 늦게 돌아와도 장소 판의 끝 글이 그 사람 이름이다."""
    name = "주인님네 농장"
    assert ran["places"] == [[when, True, name, name] for when in ("together", "later")]


@pytest.mark.parametrize("why", NOTICES)
def test_a_different_build_is_told_once(ran: dict[str, Any], why: str) -> None:
    """바깥 틀 · 허브와 게임의 판이 다를 때만, 여러 번 이어져도 대화창 줄과 알림창에 한 번이다."""
    got, count = ran["notices"][why], NOTICES[why][3]
    assert (len(got["told"]), len(got["toasts"])) == (count, count)
    assert all("새로 고쳐" in text for text in [*got["told"], *got["toasts"]])
