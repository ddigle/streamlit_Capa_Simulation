# Purpose: 텃밭마을 같이 놀기 흐름(판 장 · 청하기 · 보상과 전적 · 자리 비움)을 다리를 흉내 내 본다.

"""게임 문서의 놀이 흐름(`frontend/village/feats/play.js`)을 node 에서 그대로 들여, 부모 다리를
흉내 내 허브가 줄 말을 손으로 넣는다. 화면(DOM)이 없으면 이 모듈은 그리기만 건너뛴다.

- **이음**: 이어질 때마다 앉은 판을 묻고(`look`), 통이 비어 물리면 다음 박자에 다시 묻는다. 「판
  없음」 은 두던 판이 있을 때만 알리고, 서버가 다시 뜬 것과 끊긴 사이 끝난 것을 가른다.
- **판 장**: 앞선 장 · 다른 판의 끝난 장은 따르지 않고, 새 판의 장은 따른다. 낸 수의 답은 받음
  확인으로만 풀린다 — 상대가 먼저 내 판 번호가 올라도 두 번 내지 않는다.
- **청하기**: 막은 사람 · 「놀이 청하기 받기: 끔」 동안 온 청하기는 카드를 띄우지 않고 거절한다.
- **보상 · 전적**: 같은 번호가 되풀이해 와도 한 번이고, 다시 열어 끝난 장부터 온 판은 전적에 세지
  않는다.
- **자리 비움**: 탭이 숨은 그 자리에서 보내고, 한 번도 안 숨었으면 상태에 칸을 두지 않는다.

판 하나를 처음부터 끝까지 · 카드 · 글쇠 · 폭은 저장소 밖 하네스(`rooms.py` — 진짜 허브가 판정)가
본다. 허브 쪽 규칙은 `test_community_rooms.py` · `test_community_games.py` 다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api import community_games as games
from capa_simulation.api import community_rooms as rooms

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let ahead = 0; const real = performance.now.bind(performance);
performance.now = () => real() + ahead;
async function main() {
  const { ART, S, SC, NET, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Net = await import(input.urls.net);
  const Play = await import(input.urls.play);
  const Draw = await import(input.urls.draw);
  const quiet = 'sit net people peopleTick where sys hush deco hud hotbar log'.split(' ');
  for (const k of quiet) UI[k] = () => {};
  UI.modalOpen = () => false;
  ART.tree = [null, null, null]; SC.v = Scenes.buildVillage(); S.scene = SC.v; S.sceneKey = 'v';
  const still = { v: 1, lk: '00000', sc: 'v', x: 1, y: 1, d: 0, m: 0, fa: '', ho: '' };
  const start = ({ play = true, save = {} } = {}) => {
    const B = { out: [], last: {}, pres: [], toasts: [], i: 0 };
    UI.toast = (m) => B.toasts.push(m);
    Object.assign(S, { save: { look: '00000', coins: 0, blk: [], off: {}, ...save }, floats: [] });
    for (const f of NET.unsub.splice(0)) f();
    NET.peers.clear(); NET.connected = false;
    const me = B.me = { peer: 'p-me', by: 'by-me', name: '나', sid: 1 };
    holdStage(null, null, null, null, {
      me: () => me, onHidden: () => {}, status: () => 'live',
      features: () => ({ delta: true, dm: true, play, build: null }),
      room: {
        presence: (p) => B.pres.push(p), prefs: () => {},
        onPeers: (f) => { B.peers = f; }, onConnection: (f) => { B.conn = f; },
        onMessage: (f) => { B.mail = f; },
        send: (k, to, b) => {
          B.i += 1; B.last[k] = B.i; if (k !== 'set' && k !== 'blk') B.out.push([k, b]); return B.i;
        },
      },
    });
    Net.netInit();
    // 허브의 받음 확인 — 마지막으로 나간 그 말에
    B.ack = (k, code) => B.mail([{ k: 'ack', i: B.last[k], ok: !code, ...(code && { code }) }]);
    B.take = () => B.out.splice(0);
    B.said = () => B.toasts.splice(0);
    return B;
  };
  const tick = (ms = 500) => { ahead += ms; Play.playTick(performance.now()); };
  // 막 선 판 · 막 펼친 판은 두 번 누른 손을 받지 않는다 — 늘 그만큼 지난 뒤에 누른다(곧바로는 0)
  const press = (code, wait = 600) => {
    ahead += wait; return UI.playKey({ code, preventDefault: () => {} });
  };
  const seats = [{ by: 'by-me', name: '나' }, { by: 'by-2', name: '감자' }];
  const hands = (more) => ({ past: 0, wins: [0, 0], did: [false, false], shown: null, ...more });
  const sheet = (tb, n, more = {}) => ({
    k: 'room', tb, seats, g: 'rp', n, me: 0, turn: true, ms: 10000, st: hands(), done: null,
    away: null, again: null, ...more,
  });
  const over = (tb, n, win = 0, more = {}) => sheet(tb, n, {
    turn: false, done: { win, why: 'end' }, again: { ms: 20000, did: [false, false] }, ...more,
  });
  const none = { k: 'room', tb: null }, out = {};
  // 앉아 두고 있는 화면 하나(앞 장면의 판 · 청하기는 이름표 없는 허브로 갈아타며 걷는다)
  const clear = () => { const B = start({ play: false }); B.conn(false); B.conn(true); };
  const seated = (tb, how) => {
    clear(); const B = start(how); B.conn(true); B.ack('look'); B.mail([sheet(tb, 5)]);
    B.take(); B.said(); return B;
  };

  // 이음 — 이어질 때마다 look, 통이 비면 다음 박자에 다시
  {
    const B = start(); B.conn(true); out.look = [B.take()]; B.mail([none]); tick();
    out.look.push(B.take());
    B.conn(false); B.conn(true); const first = B.out.length; B.ack('look', 'rate'); B.take();
    tick(); out.look.push([first, B.take()]);
    out.quiet = [B.said(), UI.playBusy()];
  }
  // 판 없음 — 같은 서버면 끊긴 사이 끝난 것, 사람 열쇠가 바뀌었으면 서버가 다시 뜬 것
  for (const [why, by] of [['gone', 'by-me'], ['restart', 'by-me-2']]) {
    const B = seated('t-' + why); B.conn(false); const held = UI.playBusy(); B.me.by = by;
    B.conn(true); B.mail([none]); out[why] = [held, B.said(), UI.playBusy()];
  }
  {
    const B = seated('t-end'); B.mail([over('t-end', 6)]); B.conn(false); B.conn(true);
    B.mail([none]); out.ended = [B.said(), UI.playBusy()];
  }
  // 장 — 앞선 장은 버린다. 두는 동안 다른 판의 끝난 장은 따르지 않고, 끝난 판에 앉은 채 온 새 판은
  // 따른다(그 뒤에 옛 판의 끝난 장이 또 와도 새 판 그대로)
  {
    const B = seated('t-1'), mine = () => (press('Digit1') ? B.take().at(-1)[1] : null);
    B.mail([sheet('t-1', 4, { turn: false })]); out.older = mine(); B.ack('mv', 'rate');
    B.mail([over('t-0', 30)]); out.other = mine(); B.ack('mv', 'rate');
    B.mail([over('t-1', 6)]); out.over = mine();
    B.mail([sheet('t-2', 1), over('t-1', 7)]); out.next = mine();
  }
  // 한 수 — 답이 올 때까지 또 내지 않는다. 상대가 먼저 내 번호가 올라도 풀리지 않고, 물리면 거두고
  // 판을 다시 받는다
  {
    const B = seated('t-3'); press('Digit2'); out.once = [B.take()];
    press('Digit3'); out.once.push(B.take());
    B.mail([sheet('t-3', 6, { st: hands({ did: [false, true] }) })]); press('Digit3');
    out.once.push(B.take()); B.ack('mv', 'late'); out.once.push(B.take()); press('Digit3');
    out.once.push(B.take());
  }
  // 차례가 아니면 숫자는 도구의 것이고, 판이 없어도 그렇다. Space · E 는 두는 동안 늘 놀이가 먹는다
  {
    const B = seated('t-4'), keys = () => ['Digit1', 'Space', 'KeyE'].map((k) => press(k));
    B.mail([sheet('t-4', 6, { turn: false })]); out.keys = { wait: keys(), sent: B.take() };
    B.mail([over('t-4', 7)]); out.keys.over = keys(); clear(); out.keys.none = keys();
  }
  // 두 번 누른 손 — 판이 막 섰거나 앞 판이 막 펼쳐진 때의 둘째 누름은 그 판에 나가지 않는다
  {
    const B = seated('t-8'), shown = { h: [0, 0], win: null };
    press('Digit1', 0); out.twice = [B.take().length]; press('Digit1', 400);
    out.twice.push(B.take().length); B.ack('mv');
    B.mail([sheet('t-8', 6, { st: hands({ past: 1, shown }) })]); press('Digit1', 100);
    out.twice.push(B.take().length); press('Digit1'); out.twice.push(B.take().length);
  }
  // 청하기 — 막은 사람 · 받지 않기는 조용히 거절, 나머지는 쥔다. 늦은 카드는 스스로 걷힌다
  const asked = (ask, by, name) => ({ k: 'asked', ask, from: { by, name }, g: 'om', ms: 15000 });
  const cases = { open: {}, shut: { blk: ['감자'] }, off: { off: { play: true } } };
  for (const [why, save] of Object.entries(cases)) {
    clear(); const B = start({ save }); B.conn(true); B.take();
    B.mail([asked('a-1', 'by-2', '감자')]);
    out[why] = [UI.playBusy(), B.take(), B.said()]; tick(19000); tick(2000);
    out[why].push(UI.playBusy());
  }
  // 보상 · 전적 — 같은 번호는 한 번, 다시 하기를 누른 장이 또 와도 전적은 한 번. 다른 곳의 저장을
  // 불러오면 그 판에 없는 돈만 다시 받는다. 다시 열어 끝난 장부터 온 판은 전적에 세지 않는다
  {
    const B = seated('t-5'), paid = { rw: 'rw-1' };
    B.mail([over('t-5', 6, 0, paid)]); const one = S.save.coins, row = () => S.save.gs?.rp ?? null;
    B.mail([over('t-5', 7, 0, paid)]); out.pay = [one, S.save.coins, row()];
    S.save = { look: '00000', coins: 7, blk: [], off: {} }; Play.playSaved(); Play.playSaved();
    out.pay.push(S.save.coins - 7);
    clear(); const C = start(); C.conn(true); C.mail([over('t-6', 9, 1)]); out.pay.push(row());
    const D = seated('t-7'); D.mail([over('t-7', 6, null)]); out.pay.push(row());
  }
  // 돈만 들어오고 전적은 안 세는 길 — 두던 것을 못 본 화면에 끝난 장이 먼저 온다. 저장할 것이
  // 생겼고 손댄 것이다. 다른 곳의 저장이 오면(서버 저장의 길 그대로) 그 판에 다시 받는다
  {
    clear(); const B = start(), shape = () => [S.save.coins, S.save.gs?.rp ?? null];
    let load; const srv = { onLoad: (f) => { load = f; }, onLast: () => {}, first: () => false };
    B.me.saveKey = '0123456789abcdef';
    Object.assign(S, { srv, saveKey: B.me.saveKey, dirty: false, hand: false });
    Draw.watchSave(); B.conn(true); out.only = [[S.dirty, S.hand]];
    B.mail([over('t-9', 9, 0, { rw: 'rw-9' })]); out.only.push([S.dirty, S.hand], shape());
    load({ v: 2, coins: 7 }); out.only.push([S.dirty, S.hand], shape());
    Object.assign(S, { srv: null, saveKey: null });
  }
  // 나간 판 — 짐으로 세고, 허브에서는 이미 끝나 있었으면 뒤따라 온 장대로 한 번만 고쳐 센다.
  // 돈도 받는다
  out.quit = [0, 1, null].map((win) => {
    const B = seated('t-q' + win), shape = () => [S.save.coins, S.save.gs.rp, S.dirty, S.hand];
    Play.quit(); const got = [B.take(), UI.playBusy(), shape()];
    Object.assign(S, { dirty: false, hand: false });
    const last = over('t-q' + win, 6, win, win === 0 ? { rw: 'rw-q' } : {});
    B.mail([last]); got.push(shape()); B.mail([last]); got.push(shape().slice(0, 2)); return got;
  });
  // 자리 비움
  {
    clear(); const B = start();
    const aw = () => B.pres.splice(0).filter((p) => 'aw' in p).map((p) => p.aw);
    B.conn(true); Play.seeHidden(false); out.away = [Play.awayField(), aw()];
    Play.seeHidden(true); Play.seeHidden(true); out.away.push(aw());
    B.conn(false); B.conn(true); out.away.push(aw());
    Play.seeHidden(false); out.away.push(aw());
    const C = start({ play: false }); C.conn(true); Play.seeHidden(true);
    out.away.push([Play.awayField(), C.pres.filter((p) => 'aw' in p).length]);
  }
  // 놀이를 모르는 허브(끄개 · 앞 판) — 아무 말도 보내지 않는다
  {
    const B = start({ play: false }); B.conn(true); tick();
    out.unknown = [Play.playOn(), B.take()];
  }
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""

LOOK = ["look", None]


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 경우를 돌린 값."""
    files = {"state": "state.js", "scenes": "scenes.js", "net": "net.js", "draw": "draw.js"}
    files["play"] = "feats/play.js"
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    got = run_js_json(_RUNNER, what="village play flow", stdin=json.dumps({"urls": urls}))
    assert isinstance(got, dict)
    return got


def test_every_link_asks_for_the_table(ran: dict[str, Any]) -> None:
    """이어질 때마다 `look` 하나 — 답을 기다리는 동안 또 묻지 않고, 통이 비었다는 답이면 다음 박자에
    다시 묻는다. 앉은 판이 없던 사람에게는 아무 글도 없다."""
    assert ran["look"] == [[LOOK], [], [1, [LOOK]]]
    assert ran["quiet"] == [[], False]


@pytest.mark.parametrize(
    ("why", "line"),
    [("gone", "끊긴 사이 판이 끝났어요"), ("restart", "마을이 다시 서서 판이 끝났어요")],
)
def test_a_table_that_is_gone_says_why(ran: dict[str, Any], why: str, line: str) -> None:
    """끊긴 동안에는 판을 쥐고 있다가, 「판 없음」 을 받으면 까닭 한 줄과 함께 걷는다."""
    assert ran[why] == [True, [line], False]


def test_a_finished_table_taken_away_stays_quiet(ran: dict[str, Any]) -> None:
    """끝난 판은 허브가 시간이 지나 걷은 것이라 알리지 않고 결과도 남긴다."""
    assert ran["ended"] == [[], True]


def test_only_the_right_sheet_is_followed(ran: dict[str, Any]) -> None:
    """앞선 장 · 다른 판의 끝난 장이 와도 두던 판 그대로 둘 수 있고, 새 판은 뒤늦은 옛 장에 지지
    않는다."""
    assert ran["older"] == ran["other"] == {"tb": "t-1", "n": 5, "h": 0}
    assert ran["over"] is None
    assert ran["next"] == {"tb": "t-2", "n": 1, "h": 0}


def test_a_move_waits_for_its_own_receipt(ran: dict[str, Any]) -> None:
    """한 번 낸 뒤에는 상대가 내 판 번호가 올라도 또 내지 않는다. 물리면 판을 다시 받고 낼 수
    있다."""
    first, again, after_rise, refused, retry = ran["once"]
    assert first == [["mv", {"tb": "t-3", "n": 5, "h": 1}]]
    assert (again, after_rise) == ([], [])
    assert refused == [LOOK]
    assert retry == [["mv", {"tb": "t-3", "n": 6, "h": 2}]]


def test_keys_belong_to_the_game_only_while_playing(ran: dict[str, Any]) -> None:
    """숫자는 내가 낼 차례에만, Space · E 는 상대 차례에도 놀이가 먹는다 — 반 박자 먼저 누른
    Space 가 가게를 열거나 걸상에서 일으키지 않게. 끝난 판 · 판 없음은 그대로 둔다."""
    keys = ran["keys"]
    assert keys["wait"] == [False, True, True]
    assert keys["sent"] == []
    assert keys["over"] == keys["none"] == [False, False, False]


def test_a_double_press_never_plays_the_next_round(ran: dict[str, Any]) -> None:
    assert ran["twice"] == [0, 1, 0, 1]


def test_unwanted_invites_are_refused_quietly(ran: dict[str, Any]) -> None:
    """막은 사람 · 받지 않는 동안의 청하기는 카드 없이 거절만 나간다(서버가 다시 뜬 바로 뒤 허브에
    막은 목록이 아직 없을 때 온 것)."""
    no = [["ans", {"ask": "a-1", "yes": False}]]
    assert ran["shut"] == [False, no, [], False]
    assert ran["off"] == [False, no, [], False]
    assert ran["open"] == [True, [], [], False]


def test_a_win_is_paid_and_counted_once(ran: dict[str, Any]) -> None:
    """같은 보상 번호는 한 번만, 전적도 한 번만. 불러온 저장에 없으면 그 저장에 한 번 더 받는다."""
    one, after, row, loaded, reopened, draw = ran["pay"]
    assert one == after == loaded == 20
    assert row == [1, 0, 0]
    assert reopened is None
    assert draw == [0, 0, 1]


def test_money_without_a_tally_is_still_saved(ran: dict[str, Any]) -> None:
    """전적을 세지 않는 끝난 장의 돈도 저장할 것 · 손댄 것으로 남고, 다른 곳의 저장을 불러온 뒤에는
    그 저장에 다시 들어가 또 저장된다."""
    before, after, paid, loaded, again = ran["only"]
    assert before == [False, False]
    assert (after, paid) == ([True, True], [20, None])
    assert (loaded, again[0]) == ([True, True], 27)
    assert again[1] in (None, [0, 0, 0])


def test_leaving_a_table_that_had_already_ended_is_put_right(ran: dict[str, Any]) -> None:
    """나가면 짐이다. 그 앞에 허브에서 끝나 있던 판의 장이 오면 그 한 판을 이김 · 비김으로 고쳐
    세고 이긴 돈도 받는다 — 같은 장이 또 와도 한 번이다."""
    for tb, got, (coins, row) in zip(
        ("t-q0", "t-q1", "t-qnull"),
        ran["quit"],
        ((20, [1, 0, 0]), (0, [0, 1, 0]), (0, [0, 0, 1])),
        strict=True,
    ):
        sent, busy, left, late, twice = got
        assert (sent, busy) == ([["bye", {"tb": tb}]], False)
        assert left == [0, [0, 1, 0], True, True]
        touched = row != [0, 1, 0]
        assert late == [coins, row, touched, touched]
        assert twice == [coins, row]


def test_away_is_told_at_once_and_only_after_hiding(ran: dict[str, Any]) -> None:
    """숨은 그 자리에서 한 번 보내고, 숨은 채 다시 이어지면 다시 싣는다. 안 숨었던 화면 · 놀이를
    모르는 허브에는 칸이 없다."""
    never, first, hid, linked, shown, unknown = ran["away"]
    assert (never, first) == ({}, [])
    assert (hid, linked, shown) == ([1], [1], [None])
    assert unknown == [{}, 0]


def test_a_hub_that_does_not_know_games_hears_nothing(ran: dict[str, Any]) -> None:
    assert ran["unknown"] == [False, []]


def test_the_screen_waits_as_long_as_the_hub(ran: dict[str, Any]) -> None:
    """화면이 쥔 청하기는 허브가 끝낼 때(보여 주는 시간 + 여유)보다 늦게 스스로 걷힌다."""
    source = (GAME_DIR / "feats" / "play.js").read_text(encoding="utf-8")
    assert f"ASK_MS = {rooms.ASK_SECONDS * 1000}, LATE_MS = 5000" in source
    assert games.GRACE_SECONDS * 1000 < 5000
    assert ran["open"][0] is True
