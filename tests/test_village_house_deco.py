# Purpose: 텃밭마을 집 꾸미기 판의 갈래 · 벽지 · 바닥과 얼굴 비침 · 밤 불빛 · 새 의자를 지킨다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여 내 집 꾸미기 판을 펴 본다.

화면 · 부모 다리의 흉내는 `test_village_places.py` 의 것이고, 꾸미기 판의 DOM 은
`test_village_drag.py` 와 같은 꼴로 흉내 낸다.

- **갈래**: 가구 서른여섯은 표의 갈래(`kind`)대로 여섯 갈래(침실 · 거실 · 부엌 ·
  벽에 거는 것 · 깔개 · 불 켜는 것)에 하나씩만 서고, 그 뒤에 벽지 · 바닥이 선다.
  처음 펴면 창고에 가구가 있는 첫 갈래다.
- **목록**: 고른 갈래의 창고 가구(든 것 포함)만 서고, 비면 창고가 빈 것인지 그
  갈래만 빈 것인지 말한다.
- **벽지 · 바닥**: 그 갈래에서만 그 칸이 펴지고 단추가 여덟씩 선다. 누르면 바로
  발라지고 이웃에게 진짜 번호가 간다.
- **얼굴 비침**: 키 큰 가구 바로 뒤에 선 사람의 얼굴은 가구가 옅어져 보이고,
  진하기는 프레임을 넘어 가구가 기억한다. 키 낮은 가구는 그대로다.
- **밤 불빛**: 빛나는 가구는 (y, x) 차례로 앞의 여덟만 켜고 나머지는 꺼진 그림이다.
- **앉기**: 새 의자 둘(안락의자 · 식탁 의자)에도 앉는다. 뒤집어 놓아도 그 칸이다.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_village_places import _play

_PANEL = r"""
  const { deco: De, house: H, draw: Dr, scenes: Sc, sit: Si, S, UI } = g, out = {};
  const at = (p) => new URL(p, input.urls.deco).href;
  const Hs = await import(at('../scenes/house.js')), Art = await import(at('../art/furniture.js'));
  // 꾸미기 판 흉내 — 판을 그릴 때만 문서를 갈아 끼운다. 캔버스에는 style 만 더한다
  const nodes = {}; class El {
    constructor() {
      this.kids = []; this.attrs = {}; this.cls = new Set(); this.style = {};
      this.classList = { add: (c) => this.cls.add(c), contains: (c) => this.cls.has(c),
        toggle: (c, on) => { if (on) this.cls.add(c); else this.cls.delete(c); } };
    }
    set textContent(v) { this.text = v; this.kids = []; }
    append(...k) { this.kids.push(...k); }
    setAttribute(k, v) { this.attrs[k] = v; }
    focus() { El.focused = this; }
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; }
  }
  const bare = document.querySelector, made = document.createElement;
  const n = (q) => (nodes[q] = nodes[q] || new El());
  const onOf = (q) => n(q).kids.find((b) => b.cls.has('on') || b.className === 'on');
  const dom = (f) => {
    document.querySelector = (q) => (q.endsWith(' .on') ? onOf(q.slice(0, -4)) : n(q));
    n('#stage').style.setProperty = () => {};
    document.createElement = (t) => (t === 'canvas'
      ? Object.assign(made(t), { style: {} }) : new El());
    try { return f(); } finally { document.querySelector = bare; document.createElement = made; }
  };
  await import(input.urls.deco + '?panel'); const panel = UI.deco; UI.deco = () => false;
  const sw = (q) => n(q).kids.map((b) => [b.attrs['aria-label'], b.className || '',
    b.kids.length && b.kids[0].className]);
  const look = () => dom(() => {
    panel(); const row = n('#decoTabs'), list = n('#furnList').kids;
    return { tab: S.deco.tab, n: row.attrs['data-n'] || null,
      tabs: row.hidden ? null : row.kids.map((b) => [b.text, b.cls.has('on')]),
      list: list.filter((b) => b.className && b.className.startsWith('fi'))
        .map((b) => [b.kids[1].text, b.className === 'fi on', b.kids[0].style.width]),
      note: list.filter((b) => b.className === 'note').map((b) => b.text),
      shown: [n('#decoWalls').hidden, n('#decoFloors').hidden].map((h) => !h),
      walls: n('#decoWalls').hidden ? null : sw('#wallSw'),
      floors: n('#decoFloors').hidden ? null : sw('#floorSw') };
  });
  const home = (more, items) => {
    S.deco.hold = null; S.deco.on = false; S.save = g.save(0, more);
    if (items) S.save.house.items = items.map(([t, x, y, r = 0]) => ({ t, x, y, r }));
    Dr.encSave(); Sc.enter('h:me', null, null, 1); S.deco.tab = ''; S.deco.on = true;
  };

  // 처음 펴면 고를 것이 있는 첫 갈래 — 창고에 냉장고 하나면 부엌
  home({ inv: { fridge: 1 } }); out.first = look();
  // 서른여섯을 하나씩 창고에 — 갈래마다 그 갈래 것만
  home({ inv: Object.fromEntries(H.FURN_ALL.map((f) => [f.id, 1])) }); out.kinds = {};
  for (const id of TAB_IDS) { S.deco.tab = id; out.kinds[id] = look().list.map((r) => r[0]); }
  out.table = Object.fromEntries(H.FURN_ALL.map((f) => [f.n, f.kind]));
  // 빈 창고 · 그 갈래만 빈 창고 · 든 것
  home({ inv: {} }); out.empty = look();
  home({ inv: { fridge: 1 } }); S.deco.tab = 'bed'; out.other = look();
  S.deco.tab = 'kitchen'; De.takeFromInv('fridge'); out.held = look();
  // 벽지 · 바닥 — 그 갈래에서만 펴지고 여덟씩. 누르면 바로 발라지고 이웃에게 진짜 번호가 간다
  home({ inv: {} }); S.deco.tab = 'wallpaper'; out.walls = look();
  const w6 = dom(() => n('#wallSw').kids[6]); if (w6) dom(() => w6.onclick({ detail: 1 }));
  out.painted = [S.save.house.w, g.tick().hx];
  out.after = (look().walls || []).map((b) => b[1]);
  S.deco.tab = 'flooring'; out.floors = look(); const f5 = n('#floorSw').kids[5];
  // 글쇠로 누르면(detail 0) 다시 그린 줄에서 고른 단추가 초점을 잇는다
  El.focused = null; UI.deco = panel;
  if (f5) dom(() => f5.onclick({ detail: 0 }));
  UI.deco = () => false;
  out.floored = [S.save.house.f, El.focused && El.focused.attrs['aria-label']];
  S.deco.tab = 'gone'; out.lost = look().tab;

  // 얼굴 비침 — 장식장(5,4 · 세 칸) 바로 뒤(6,3)에 선 나. 탁자(2,6) 뒤(2,5)는 키가 낮다
  home({}, [['cabinet', 5, 4], ['table', 2, 6], ['closet', 8, 6]]); S.deco.on = false;
  const items = S.save.house.items, pick = (t) => {
    const L = [], x = items.find((i) => i.t === t).x * 16 - 1;
    Hs.drawRoom({ drawImage() {} }, S.save.house, L);
    return L.find((o) => o.spr.width === H.FURN_BY[t].w * 16 + 2 && o.x === x);
  };
  const cab = pick('cabinet'); out.same = [cab === pick('cabinet'), cab.see, cab.fade];
  const foot = (x, y) => [x * 16 + 8, y * 16 + 11];
  g.stand(6, 3);
  out.hides = [Dr.hidesFace(cab, S.me.x, S.me.y), Dr.hidesFace(pick('table'), ...foot(2, 5)),
    Dr.hidesFace(pick('closet'), ...foot(9, 5))];
  for (let k = 0; k < 40; k++) g.frame();
  out.faded = pick('cabinet').fade;
  g.stand(6, 7); for (let k = 0; k < 40; k++) g.frame();
  out.back = pick('cabinet').fade;

  // 밤 불빛 — 스탠드 열을 뒤섞어 놓으면 (y, x) 차례로 앞의 여덟만 켜고 둘은 꺼진 그림
  const lamps = [[4, 3], [9, 2], [1, 3], [6, 2], [5, 3], [10, 2], [2, 3], [7, 2], [3, 3], [8, 2]];
  const room = { w: 0, f: 0, items: lamps.map(([x, y]) => ({ t: 'lamp', x, y, r: 0 })) };
  const glow = [], L = []; Hs.roomLights(room, glow); Hs.drawRoom({ drawImage() {} }, room, L);
  const dark = Art.furnSprite('lamp', 0, true);
  out.lit = { n: glow.length, on: L.filter((o) => o.spr === Art.furnSprite('lamp', 0)).length,
    off: room.items.filter((it, k) => L[k].spr === dark).map((it) => [it.x, it.y]) };

  // 새 의자 — 안락의자(3,5) · 뒤집은 식탁 의자(8,5)
  home({}, [['armchair', 3, 5], ['dining_chair', 8, 5, 1], ['sofa', 5, 3]]); S.deco.on = false;
  out.seats = Si.seatsHere().map((s) => [s.x, s.y, s.dir]);
  const sit = (x, y) => {
    g.stand(x, y + 1); const s = Si.seatAt(x, y), sat = !!s && Si.sitSeat(s) !== false;
    const got = [sat, S.me.po, S.me.seat && [S.me.seat.x, S.me.seat.y]]; Si.standUp(); return got;
  };
  out.arm = sit(3, 5); out.dining = sit(8, 5);
  return out;
"""

IDS = ["bed", "living", "kitchen", "wall", "floor", "light", "wallpaper", "flooring"]
NAMES = ["침실", "거실", "부엌", "벽에 거는 것", "깔개", "불 켜는 것", "벽지", "바닥"]
WALLS = ["크림 꽃무늬", "민트 줄무늬", "나무 판자", "하늘 물방울"]
WALLS += ["분홍 잔꽃", "연두 세로줄", "붉은 벽돌", "밤하늘 별"]
FLOORS = ["밝은 나무", "체크 타일", "짙은 나무", "분홍 카펫"]
FLOORS += ["하얀 나무", "하늘 타일", "빗살 나무", "초록 카펫"]


@pytest.fixture(scope="module")
def ran() -> Any:
    return _play(_PANEL.replace("TAB_IDS", repr(IDS)), "village house deco")


def test_the_first_tab_is_one_with_something_to_take(ran: Any) -> None:
    first = ran["first"]
    assert first["tab"] == "kitchen" and first["n"] == "8"
    assert first["tabs"] == [[n, n == "부엌"] for n in NAMES]
    assert [row[:2] for row in first["list"]] == [["냉장고", False]]


def test_every_piece_stands_in_its_own_kind(ran: Any) -> None:
    kinds, table = ran["kinds"], ran["table"]
    assert set(kinds) == set(IDS)
    every = [name for k in IDS[:6] for name in kinds[k]]
    assert sorted(every) == sorted(table) and len(every) == 36
    assert all(table[name] == k for k in IDS[:6] for name in kinds[k])
    assert kinds["wallpaper"] == kinds["flooring"] == []


def test_the_thumbnail_box_does_not_squash_a_tall_piece(ran: Any) -> None:
    """냉장고(18×38)도 줄이지 않고 그대로 선다 — 작은 그림 상자는 54."""
    assert ran["first"]["list"][0][2] == "18px"


def test_an_empty_list_says_why(ran: Any) -> None:
    assert ran["empty"]["note"] == ["창고가 비었어요 — 마을 가게에서 가구를 사요"]
    assert ran["empty"]["tab"] == "bed"
    assert ran["other"]["note"] == ["창고에 이 갈래 가구가 없어요"] and ran["other"]["list"] == []
    assert ran["held"]["list"][0][:2] == ["냉장고", True] and ran["held"]["note"] == []


def test_wallpaper_and_flooring_open_only_on_their_tab(ran: Any) -> None:
    walls, floors = ran["walls"], ran["floors"]
    assert walls["shown"] == [True, False] and walls["floors"] is None and walls["list"] == []
    assert [b[0] for b in walls["walls"]] == WALLS
    assert [b[1] for b in walls["walls"]] == ["on"] + [""] * 7
    assert all(b[2] == "dk-pat" for b in walls["walls"])
    assert floors["shown"] == [False, True] and [b[0] for b in floors["floors"]] == FLOORS
    assert ran["first"]["shown"] == [False, False]


def test_a_new_wallpaper_is_on_at_once_and_told(ran: Any) -> None:
    w, hx = ran["painted"]
    assert w == 6 and hx[0] == "G"
    assert ran["after"] == [""] * 6 + ["on", ""]
    assert ran["floored"] == [5, "하늘 타일"]
    assert ran["lost"] == "bed"


def test_a_face_behind_a_tall_piece_shows_through(ran: Any) -> None:
    same, see, fade = ran["same"]
    assert same is True and see == 0.4 and fade == 1
    assert ran["hides"] == [True, False, True]
    assert ran["faded"] < 0.45 and ran["back"] > 0.99


def test_only_the_first_eight_lights_are_on_at_night(ran: Any) -> None:
    assert ran["lit"] == {"n": 8, "on": 8, "off": [[4, 3], [5, 3]]}


def test_the_new_chairs_can_be_sat_on(ran: Any) -> None:
    assert [3, 5, 0] in ran["seats"] and [8, 5, 0] in ran["seats"]
    assert ran["arm"] == [True, 2, [3, 5]]
    assert ran["dining"] == [True, 2, [8, 5]]
