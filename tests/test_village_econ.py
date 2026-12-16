# Purpose: 텃밭마을의 「오늘」(한국 0시) · 이긴 보상 · 전적 · 출석 도장과 도장 카드의 이음을 본다.

"""게임 문서의 동전 규칙(`frontend/village/rules/econ.js`)과 「오늘」(`base.js` 의 `today`)을
node 에서 그대로 들여 벡터(`tests/fixtures/community/village_econ.json`)와 견준다. 값 표가 바뀌면
벡터도 함께 고친다.

- **오늘**: 다리가 주는 서버 시각 → PC 시계 차례. 한국 0시에만 바뀐다. 서버 시각을 받은 자리에서는
  PC 시계를 돌려도 그대로다.
- **이긴 보상**: 하루 합 200원 · 보상 번호 하나에 한 번(날이 바뀌어도) · 진 사람이 잃는 것은 없다.
- **출석 도장**: 하루 한 번 · 모두 몇 번째인가로만 덤 · 쉬어도 이어짐 · 창 둘이 같은 날 저마다
  찍으면 하나만 남음.

도장 카드(`feats/stamp.js`)는 작은 가짜 DOM 위에서 실제로 돌린다 — 뜨는 자리 · 찍자마자 적기 ·
닫은 날 · 초점. 그림 · 겹침 · 폭은 저장소 밖 하네스(`stamp.py`), 서버 저장과 함께는 저장소 밖 E2E
(`store_mix.py` 의 `stamp`)가 본다.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

from capa_simulation.api import community_games as games
from capa_simulation.api import community_rooms as rooms

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "community" / "village_econ.json").read_text(
        encoding="utf-8"
    )
)
KST = timezone(timedelta(hours=9))
# 실제 날의 기준 — 2026-12-15 10:00(한국)
NOON = int(datetime(2026, 12, 15, 10, tzinfo=KST).timestamp() * 1000)

_PRELUDE = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const run = (main) => main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""

_RULES = (
    _PRELUDE
    + r"""
run(async () => {
  const E = await import(input.urls.econ), B = await import(input.urls.base);
  const Save = await import(input.urls.save);
  const Look = await import(input.urls.look), Pet = await import(input.urls.pet);
  const V = input.v, DAY = 1000, realNow = Date.now;
  const out = {
    table: E.ECON,
    wear: Object.values(Look.WEAR).flat().filter((w) => !w.free).map((w) => w.id),
    pet_wear: Pet.PWEAR.map((w) => w.id),
    edge: input.edges.map(([a, b]) => [B.realDay(a), B.realDay(b)]),
    stamp_pay: V.stamp_pay.map((_, i) => E.stampPay(i + 1)),
    gain: V.gain.map((c) => E.gain(c.coins, c.n)),
    fix_att: V.fix_att.map((c) => E.fixAtt(c.raw, DAY)),
    fix_win: V.fix_win.map((c) => E.fixWin(c.raw, DAY)),
    fix_gs: V.fix_gs.map((c) => E.fixGs(c.raw)),
    days_ahead: V.days_ahead.map((c) => E.daysAhead(c.save, DAY)),
    pay: V.pay.map(({ save, steps }) => {
      const got = steps.map(([rw, g, day]) => E.payWin(save, { rw, g, day }));
      return [got, save.coins, save.win];
    }),
    count: V.count.map(({ gs, steps }) => {
      const save = { gs }; for (const [g, end] of steps) E.countGame(save, g, end); return save.gs;
    }),
    recount: [['win', [2, 3, 1]], ['draw', [2, 3, 1]], ['lose', [2, 3, 1]], ['?', [2, 3, 1]],
      ['win', [0, 0, 0]]].map(([end, rp]) => {
      const save = { gs: { rp } }; E.recountGame(save, 'rp', 'lose', end);
      E.recountGame(save, 'zz', 'lose', 'win'); return save.gs.rp;
    }),
    stamp: V.stamp.map(({ save, steps }) => {
      const ops = { take: (d) => E.takeStamp(save, d), shut: (d) => void E.shutStamp(save, d),
        show: (d) => E.stampShow(save.att, d), on: (d) => E.stampOn(save.att, d) };
      const got = steps.map(([k, d]) => ops[k](d) ?? null);
      return [got, save.coins, save.att];
    }),
  };
  // 번호는 마지막 30개
  { const save = { coins: 0 };
    for (let k = 0; k < 40; k++) E.payWin(save, { rw: 'r' + k, g: 'rp', day: DAY + k });
    out.ids = [save.win.ids.length, save.win.ids[0], save.win.ids[29], save.coins]; }

  // 오늘 — 서버 시각 → PC 시계. 던지거나 수가 아니면 PC 시계다
  Date.now = () => input.noon;
  const day = B.today(), reads = {};
  for (const [why, read] of Object.entries({
    server: () => input.noon + 3 * 864e5, none: () => null, nan: () => NaN, text: () => '1',
    boom: () => { throw new Error('막힘'); },
  })) { B.holdClock(read); reads[why] = B.today() - day; }
  B.holdClock(() => input.noon);
  Date.now = () => input.noon + 864e5; reads.pcAhead = B.today() - day;
  B.holdClock(null); reads.unplugged = B.today() - day;
  Date.now = () => input.noon;
  out.today = { day, reads, frame: B.dayNow() };

  // PC 시계가 하루 늦은 사람 — 서버 시각을 먼저 꽂으면 오늘 찍은 도장이 어제로 잘리지 않는다
  const kept = { v: 2, coins: 0, att: { n: 3, d: day, s: day } };
  Date.now = () => input.noon - 864e5;
  const late = (plugged) => {
    B.holdClock(plugged ? () => input.noon : null); const save = Save.fixSave(kept);
    B.holdClock(() => input.noon); return E.takeStamp(save, B.today());
  };
  out.late = [late(false), late(true)]; B.holdClock(null); Date.now = () => input.noon;

  // 저장을 거쳐도 남는다 · v1 에서 옮긴 판은 첫 도장부터 · 뒤 판의 맨 위 칸도 그대로
  const later = { v: 2, coins: 900, att: { n: 7, d: day, s: day }, zz: { day: 1 },
    win: { d: day, sum: 60, ids: ['a'] }, own: ['bow'], farm: { day: 1, t: [], zz: [1] } };
  const back = Save.parseSave(Save.saveText(Save.fixSave(later), 6), 2);
  out.through = { att: back.att, zz: back.zz, win: back.win, own: back.own,
    inner: 'zz' in back.farm, v1: Save.fixSave({ v: 1, coins: 10, att: { n: 3 } }).att };

  // 창 둘이 같은 날 저마다 찍음 — 실제 여는 길 · 쓰는 판정으로
  { const disk = new Map(), KEY = 'person_0001', at = Save.SAVE_PREFIX + KEY;
    const open = () => {
      const o = Save.openSave((k) => disk.get(k) ?? null, KEY); return { save: o.save, gen: o.gen };
    };
    const write = (w, moved) => {
      const cur = Save.parseSave(disk.get(at) ?? null, 2);
      const step = Save.saveStep(moved, Save.genOf(cur), w.gen);
      if (step === 'take') { w.save = Save.fixSave(cur); w.gen = Save.genOf(cur); }
      if (step !== 'write') return step;
      w.gen = Save.nextGen(w.gen, input.noon); disk.set(at, Save.saveText(w.save, w.gen));
      return step;
    };
    write(open(), false); const a = open(), b = open();
    const got = [E.takeStamp(a.save, day), write(a, false), E.takeStamp(b.save, day),
      write(b, false)];
    const c = open(), d = open(); E.takeStamp(c.save, day + 1); write(c, false);
    out.windows = { got, b: [b.save.coins, b.save.att.n], again: E.takeStamp(b.save, day),
      moved: [write(d, true), Save.pullStep(true, true, c.gen, d.gen)] }; }
  Date.now = realNow;
  return out;
});
"""
)


def _urls(**paths: str) -> dict[str, str]:
    return {name: (GAME_DIR / path).as_uri() for name, path in paths.items()}


def _ms(text: str) -> int:
    return round(datetime.fromisoformat(text).timestamp() * 1000)


@pytest.fixture(scope="module")
def rules() -> dict[str, Any]:
    data = {
        "urls": _urls(
            econ="rules/econ.js",
            base="base.js",
            save="rules/save.js",
            look="rules/look.js",
            pet="rules/pet.js",
        ),
        "v": VECTORS,
        "edges": [[_ms(case["a"]), _ms(case["b"])] for case in VECTORS["day_edge"]],
        "noon": NOON,
    }
    got = run_js_json(_RULES, what="village econ", stdin=json.dumps(data, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _differ(cases: list[dict[str, Any]], got: list[Any], *keys: str) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩 — keys 를 주면 그 칸들을 차례로 묶어 견준다."""
    assert len(got) == len(cases)
    wants = [[case[k] for k in keys] if keys else case["want"] for case in cases]
    return "\n".join(
        f"{case['why']}: 기대 {want!r} · 실제 {value!r}"
        for case, want, value in zip(cases, wants, got, strict=True)
        if value != want
    )


def test_the_value_table_is_one_place(rules: dict[str, Any]) -> None:
    """값 표는 벡터 그대로이고, 보상이 있는 놀이는 허브가 아는 놀이 넷과 같다."""
    assert rules["table"] == VECTORS["table"]
    assert set(rules["table"]["win"]) - {"day"} == set(games.GAMES)
    assert rules["stamp_pay"] == VECTORS["stamp_pay"]
    assert sum(VECTORS["stamp_pay"][:10]) == 1300


def test_every_thing_for_sale_has_a_price(rules: dict[str, Any]) -> None:
    """값의 열쇠는 입는 것 표의 id 와 하나도 빠짐 · 남음 없이 같고, 값은 모두 0 보다 크다."""
    table = rules["table"]
    assert list(table["wear"]) == rules["wear"]
    assert list(table["petWear"]) == rules["pet_wear"]
    assert len({*table["wear"], *table["petWear"]}) == 24 + 12
    assert sum(table["wear"].values()) == 70400
    assert sum(table["petWear"].values()) == 5700
    assert sum(table["stage"]["farm"] + table["stage"]["house"]) == 26500
    assert len(table["goods"]) == 3
    paid = [*table["wear"].values(), *table["petWear"].values(), *table["herd"].values()]
    assert min(paid + table["goods"] + [table["feed"]]) > 0


def test_the_real_day_turns_at_korean_midnight(rules: dict[str, Any]) -> None:
    start = date(1970, 1, 1)
    for case, (a, b) in zip(VECTORS["day_edge"], rules["edge"], strict=True):
        days = [(datetime.fromisoformat(case[k]).astimezone(KST).date() - start).days for k in "ab"]
        assert [a, b] == days, case["why"]
        assert (a == b) is case["same"], case["why"]


def test_today_asks_the_server_then_the_pc_clock(rules: dict[str, Any]) -> None:
    got = rules["today"]
    assert got["day"] == (date(2026, 12, 15) - date(1970, 1, 1)).days
    assert got["reads"] == {
        "server": 3,
        "none": 0,
        "nan": 0,
        "text": 0,
        "boom": 0,
        "pcAhead": 0,
        "unplugged": 1,
    }
    # 서버 시각을 뽑은 뒤라 게임 하루(5분)도 PC 시계다
    assert got["frame"] == (NOON - 1767225600000) // 300000


def test_the_clock_is_plugged_before_the_save_is_read(rules: dict[str, Any]) -> None:
    """서버 시각 없이 판을 맞추면 PC 시계가 하루 늦은 사람이 같은 날 또 찍는다."""
    assert rules["late"] == [100, 0]
    entry = (GAME_DIR / "game.js").read_text(encoding="utf-8")
    assert 0 < entry.index("holdClock((") < entry.index("= loadSave()")


def test_broken_fields_go_back_one_by_one(rules: dict[str, Any]) -> None:
    for name in ("fix_att", "fix_win", "fix_gs", "days_ahead", "gain"):
        assert not _differ(VECTORS[name], rules[name]), name


def test_winning_pays_once_and_stops_at_the_day_sum(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["pay"], rules["pay"], "want", "coins", "win")
    assert rules["ids"] == [30, "r10", "r39", 800]


def test_the_hub_reward_id_is_one_we_accept() -> None:
    made = rooms._mint()
    assert 1 <= len(made) <= 40
    assert made.isascii() and made.replace("-", "").replace("_", "").isalnum()


def test_games_are_tallied(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["count"], rules["count"])
    # 짐으로 센 한 판을 끝난 대로 고친다 — 판 수는 그대로, 모르는 끝이면 손대지 않고, 0 아래로
    # 가지 않는다
    assert rules["recount"] == [[3, 2, 1], [2, 2, 2], [2, 3, 1], [2, 3, 1], [1, 0, 0]]


def test_one_stamp_a_day_and_nothing_is_lost_by_resting(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["stamp"], rules["stamp"], "want", "coins", "att")


def test_stamps_survive_the_save(rules: dict[str, Any]) -> None:
    """맨 위 칸이라 다시 맞춰도 남는다(`farm` 안에 두면 사라진다). 옮긴 v1 판은 첫 도장부터."""
    got, day = rules["through"], rules["today"]["day"]
    assert got["att"] == {"n": 7, "d": day, "s": day}
    assert got["win"] == {"d": day, "sum": 60, "ids": ["a"]}
    assert (got["zz"], got["own"], got["inner"]) == ({"day": 1}, ["bow"], False)
    assert got["v1"] == {"n": 0, "d": 0, "s": 0}


def test_two_windows_leave_one_stamp(rules: dict[str, Any]) -> None:
    got = rules["windows"]
    assert got["got"] == [100, "write", 100, "take"]
    assert (got["b"], got["again"]) == ([250, 1], 0)
    assert got["moved"] == ["stay", True]


_CARD = (
    CANVAS_JS
    + _PRELUDE
    + r"""
class Node {
  constructor(tag) {
    Object.assign(this, { tag, kids: [], up: null, hidden: false, className: '', disabled: false,
      style: {}, attrs: {}, text: '' });
  }
  set textContent(v) { for (const k of this.kids) k.up = null; this.kids = []; this.text = v; }
  get textContent() { return this.text + this.kids.map((k) => k.textContent ?? '').join(''); }
  append(...more) { for (const k of more) { k.up = this; this.kids.push(k); } }
  setAttribute(k, v) { this.attrs[k] = v; }
  contains(n) { for (let x = n; x; x = x.up) if (x === this) return true; return false; }
  get isConnected() { return roots.some((r) => r.contains(this)); }
  focus() { document.activeElement = this; }
  click() { if (!this.disabled && this.onclick) this.onclick(); }
}
const canvas = document.createElement, at = {}, roots = [];
for (const id of ['#stampCard', '#side', '#sayLive']) roots.push(at[id] = new Node(id));
at['#stampCard'].hidden = at['#side'].hidden = true;
const face = new Node('game');
document.createElement = (tag) => (tag === 'canvas' ? Object.assign(canvas(), { style: {} })
  : new Node(tag));
document.querySelector = (s) => at[s] ?? null;
document.activeElement = face;
let narrow = false;
globalThis.matchMedia = () => ({ matches: narrow });
run(async () => {
  const shelf = new Map();
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: (k) => shelf.get(k) ?? null, setItem: (k, v) => shelf.set(k, v),
  } });
  globalThis.addEventListener = () => {};
  const { S, SC, UI, holdStage } = await import(input.urls.state);
  const Draw = await import(input.urls.draw), Stamp = await import(input.urls.stamp);
  const Save = await import(input.urls.save), B = await import(input.urls.base);
  const E = await import(input.urls.econ);
  const now = performance.now.bind(performance); let skip = 0; performance.now = () => now() + skip;
  let clock = input.noon, modal = false, busy = false, status = 'live', hud = 0;
  B.holdClock(() => clock);
  const at1 = Save.SAVE_PREFIX + 'person_0001', disk = () => Save.parseSave(shelf.get(at1), 2);
  holdStage(face, null, null, null, { status: () => status, me: () => ({}), room: {} });
  for (const k of ['hotbar', 'deco', 'people', 'net', 'sys', 'toast']) UI[k] = () => {};
  UI.hud = () => { hud += 1; }; UI.modalOpen = () => modal; UI.playBusy = () => busy;
  SC.v = { key: 'v' }; SC.f = { key: 'f' }; S.scene = SC.v; S.saveKey = 'person_0001';
  S.me = { x: 100, y: 100 }; S.fx = []; S.floats = [];
  const fresh = (att) => { S.save = Save.fixSave({ v: 2, coins: 150, att }); S.saveGen = 0;
    S.dirty = false; shelf.clear(); Draw.markDirty(); Draw.writeSave(); };
  const day = B.today(), card = at['#stampCard'], out = { day };
  const tick = (ms = 500) => {
    skip += ms; Stamp.stampTick(performance.now()); return !card.hidden;
  };
  const goOf = (box) => box.kids.flatMap((k) => [k, ...k.kids]).find((k) => k.tag === 'button');
  const count = (box) => box.kids.filter((k) => k.className.split(' ')[0] === 'on').length;

  // 이음이 서기 전의 느린 박자는 아무 일도 하지 않는다
  fresh(null); Stamp.stampTick(0); Stamp.stampSaved(); out.idle = card.hidden;
  Stamp.stampInit();
  const row = card.kids[0], go = goOf(card), shut = card.kids[1].kids[1];
  Stamp.stampWait(7000); out.wait = [tick(6000), tick(1500)];
  out.first = [document.activeElement === face, at['#sayLive'].textContent, go.textContent,
    count(row), row.kids.length, row.kids.map((k) => +(k.className === 'more'))];

  // 안 뜨는 자리 — 걸리는 것이 걷히면 다시 뜬다
  const blocked = {};
  const hold = (why, on, off) => { on(); const a = tick(); off(); blocked[why] = [a, tick()]; };
  hold('farm', () => { S.scene = SC.f; }, () => { S.scene = SC.v; });
  hold('modal', () => { modal = true; }, () => { modal = false; });
  hold('play', () => { busy = true; }, () => { busy = false; });
  hold('moved', () => { status = 'moved'; }, () => { status = 'live'; });
  hold('side', () => { narrow = true; at['#side'].hidden = false; },
    () => { narrow = false; at['#side'].hidden = true; });
  at['#side'].hidden = false; blocked.wideSide = [tick()]; at['#side'].hidden = true;
  out.blocked = blocked;

  // 찍는다 — 바로 적고, 초점은 캔버스로, 0.7초 뒤 느린 박자에 걷힌다
  go.focus(); go.click();
  out.pressed = { coins: S.save.coins, att: S.save.att, disk: [disk().coins, disk().att], hud,
    floats: S.floats.map((f) => f.text), live: at['#sayLive'].textContent, text: go.textContent,
    off: go.disabled, on: count(row), hit: row.kids[0].className, dirty: S.dirty,
    focus: document.activeElement === face };
  out.gone = [tick(400), tick(400), tick()];
  go.disabled = false; go.click(); out.twice = [S.save.coins, S.floats.length];

  // 같은 날 다시 열어도 안 뜨고, 다음 날은 켜 둔 채로도 뜬다
  S.save = Save.fixSave(disk()); out.reopen = tick();
  clock += 864e5; out.next = [tick(), go.disabled, go.textContent];

  // 닫는다 — 초점은 캔버스로, 그날은 안 뜬다. Esc 도 같고, 닫을 것이 없으면 쓰지 않는다
  shut.focus(); shut.click();
  out.shut = [card.hidden, S.save.att, S.dirty, document.activeElement === face, tick()];
  fresh(null); tick(); out.esc = [UI.stampEsc(), S.save.att, card.hidden, UI.stampEsc()];

  // 게시판 — 닫은 날에도 찍힌다. 초점은 닫기 단추로
  { const board = new Node('board'), x = new Node('x'); roots.push(board);
    board.querySelector = (s) => (s === '.x' ? x : null); board.append(x);
    Stamp.stampBoard(board); const [, title, box, press] = board.kids;
    const look = () => [title.textContent, count(box), press.textContent, press.disabled,
      box.attrs['aria-label']];
    const before = look(), money = box.kids.map((k) => k.textContent);
    press.focus(); press.click();
    const after = look(), mine = [S.save.coins, document.activeElement === x];
    clock += 864e5; modal = true; tick(); const next = look(); modal = false;
    out.board = { before, money, after, mine, next, size: box.kids[0].kids[0].style.width }; }

  // 다른 창이 먼저 찍었다 — 내 도장은 없던 것이 되고 동전도 그 판의 것이다
  fresh(null); tick();
  { const other = Save.fixSave(disk()); E.takeStamp(other, B.today());
    shelf.set(at1, Save.saveText(other, S.saveGen + 1)); S.floats = [];
    go.click(); out.other = [S.save.coins, S.save.att.n, S.floats.length, tick()]; }

  // 앞날로 적힌 판 — 여는 길이 오늘로 고쳐 판에 다시 적는다. 오늘은 쉬고 내일은 찍힌다
  { const ahead = B.today() + 900;
    const bad = { ...Save.fixSave(null), coins: 10, att: { n: 4, d: ahead, s: ahead } };
    shelf.set(at1, JSON.stringify({ ...bad, gen: 5 })); Draw.loadSave();
    const marked = [S.dirty, S.hand]; Draw.writeSave();
    const shown = tick(); clock += 864e5;
    out.ahead = { marked, disk: disk().att.d - ahead + 900, shown, next: tick() };
    // 켜 둔 사이 시계가 뒤로 가도(날이 바뀐 것을 본 박자) 같다
    clock -= 3 * 864e5; go.click(); tick();
    out.back = [S.save.att.d - B.today(), S.dirty]; }
  return out;
});
"""
)


@pytest.fixture(scope="module")
def card() -> dict[str, Any]:
    data = {
        "urls": _urls(
            state="state.js",
            draw="draw.js",
            stamp="feats/stamp.js",
            save="rules/save.js",
            base="base.js",
            econ="rules/econ.js",
        ),
        "noon": NOON,
    }
    got = run_js_json(_CARD, what="village stamp card", stdin=json.dumps(data))
    assert isinstance(got, dict)
    return got


def test_the_card_comes_by_itself_and_takes_no_focus(card: dict[str, Any]) -> None:
    assert card["idle"] is True
    assert card["wait"] == [False, True]
    focus, live, text, on, cells, more = card["first"]
    assert (focus, live) == (True, "오늘 출석 도장을 찍을 수 있어요")
    assert (text, on, cells) == ("출석 도장 · +100원", 0, 10)
    assert more == [0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def test_the_card_steps_aside(card: dict[str, Any]) -> None:
    """농장 · 창 · 놀이 · 밀린 창 · 좁은 화면의 「사람들」 판에서는 걷히고, 지나면 다시 뜬다."""
    got = card["blocked"]
    assert got.pop("wideSide") == [True]
    assert got == {why: [False, True] for why in ("farm", "modal", "play", "moved", "side")}


def test_a_press_is_written_at_once_and_only_once(card: dict[str, Any]) -> None:
    got, day = card["pressed"], card["day"]
    att = {"n": 1, "d": day, "s": day}
    assert (got["coins"], got["att"], got["disk"]) == (250, att, [250, att])
    assert (got["hud"], got["floats"]) == (1, ["+100원"])
    assert got["live"] == "출석 도장을 찍었어요 · +100원"
    assert (got["text"], got["off"], got["on"]) == ("오늘은 찍었어요", True, 1)
    assert (got["hit"], got["dirty"], got["focus"]) == ("on hit", False, True)
    assert card["gone"] == [True, False, False]
    assert card["twice"] == [250, 1]
    assert card["reopen"] is False
    assert card["next"] == [True, False, "출석 도장 · +100원"]


def test_a_shut_card_stays_shut_for_the_day(card: dict[str, Any]) -> None:
    day = card["day"]
    assert card["shut"] == [True, {"n": 1, "d": day, "s": day + 1}, True, True, False]
    assert card["esc"] == [True, {"n": 0, "d": 0, "s": day + 1}, True, False]


def test_the_board_takes_a_stamp_too(card: dict[str, Any]) -> None:
    got = card["board"]
    assert got["before"] == [
        "출석 도장",
        0,
        "도장 찍기 · +100원",
        False,
        "도장 10칸 가운데 0칸 찍음",
    ]
    assert got["money"] == [f"{won}원" for won in VECTORS["stamp_pay"][:10]]
    assert got["after"] == ["출석 도장", 1, "오늘은 찍었어요", True, "도장 10칸 가운데 1칸 찍음"]
    assert got["mine"] == [250, True]
    # 펼쳐 둔 채 날이 바뀌면 다시 찍을 수 있다
    assert got["next"][1:4] == [1, "도장 찍기 · +100원", False]
    assert got["size"] == "38px"


def test_another_window_got_there_first(card: dict[str, Any]) -> None:
    assert card["other"] == [250, 1, 0, False]


def test_a_day_ahead_is_written_back_as_today(card: dict[str, Any]) -> None:
    """읽을 때만 자르면 날마다 다시 「오늘」 이 되어 그 앞날이 올 때까지 못 찍는다."""
    assert card["ahead"] == {"marked": [True, False], "disk": 0, "shown": False, "next": True}
    assert card["back"] == [0, True]
