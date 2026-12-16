# Purpose: 텃밭마을 강아지 · 고양이가 새끼에서 다 자라는 순간(내 것 · 이웃 것)을 지킨다.

"""게임 문서를 node 에서 그대로 들여(`test_village_places.py` 의 화면 · 다리 흉내와
`test_village_pet_walk.py` 의 동물 판 심기) 실제 날(`base.holdClock`)을 옮기고 0.5초
돌림의 부품 `slow` 를 손으로 부른다(시험 화면에서는 그 타이머가 서지 않는다).

- **내 동물**: 다섯 밤이 지나도 곧바로 자라지 않는다 — 사람이 보고 있을 때(마지막
  손놀림이 10초 안 · 열린 창 · 놀이 판 · 청하기 카드 없음 · 밀린 창 아님 · 데리고 나와
  있음) 걸쇠가 서고, 동물 둘레에 반짝임 · 하트와 알림 한 번 · 대화창 한 줄(조용히)이
  뜬다. 저장 표시는 날 넘김(`markQuiet`)이라 사람이 손댄 것이 아니다. 넷째 밤은 새끼다.
- **기다리지 않고**(`growNow`): 같은 순간이 보이고 사람이 손댄 것으로 적는다.
- **이웃**: 받은 `pt` 가 같은 종류의 새끼 → 다 자람으로 바뀐 때 반짝임 · 하트. 처음 본
  사람 · 막은 사람 · 다른 종류로 바꾼 것은 없고, 한 사람의 이 순간은 내 화면에 있는 동안
  종류마다 한 번.
- **카드**: 모습이 바뀐 그 동물의 카드는 다시 채우라고 부른다(`UI.petCardFresh`).
- **다른 판**: 다른 창에서 이미 자란 판을 받으면 반짝임 없이 모습만 바뀐다.
- **문**: 자라기 문을 닫은 사본은 저절로도 손으로도 자라지 않고 걸쇠도 그대로다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_pet_walk import _PETS, PET_FILES
from test_village_places import _STAGE, GAME_DIR

GROW_FILES = {**PET_FILES, "dm": "feats/dm.js"}
GROWN = "콩이 · 다 자랐어요"
NONE = {"fx": 0, "hearts": 0}
ONCE = {"fx": 16, "hearts": 1}

# 실제 날을 손으로 옮기는 시계 · 0.5초 돌림 · 글쇠 하나 · 지금 모습 읽기 — 장면들이 함께 쓴다
_TOOLS = r"""
  const P = g.pet, In = g.input, Dm = g.dm, B = g.base, DAY = 864e5, sys = [], fresh = [];
  const GROWN = '콩이 · 다 자랐어요';
  UI.sys = (m, quiet) => sys.push([m, !!quiet]);
  UI.petCardFresh = (k) => fresh.push(k);
  const freshOf = (k) => fresh.filter((x) => x === k).length;
  let wall = Date.now(); B.holdClock(() => wall);
  const day0 = B.today();
  const slow = () => St.tellAll('slow', now);
  In.bindInput();
  // 게임 안 글쇠 하나 — 손놀림 자리(S.actT)는 실제 듣기가 적는다
  const SHIFT = { code: 'ShiftLeft', key: 'Shift', preventDefault() {} };
  const press = () => { for (const f of heard.keydown) f(SHIFT); };
  const heart = A.heartSprite();
  const hearts = () => g.frame().filter((l) => l[1] === 'drawImage' && l[2] === heart).length;
  const sentPt = () => full().pt || '';
  const mineNow = () => ({
    g: S.save.pet.a[S.save.pet.k].g, head: sentPt()[0] || '',
    toasts: told.filter((t) => t === GROWN).length, lines: sys.filter(([m]) => m === GROWN),
    dirty: !!S.dirty, hand: !!S.hand });
  const at = (x, y) => ({ x: x * 16 + 8, y: y * 16 + 11 });
  const pup = (more) => ({ k: 0, out: 1, hi: 1, a: [one(more), null] });
"""

_OWN = r"""
  const out = {};
  start(); g.stand(20, 17); S.me.dir = 0;
  // 넷째 밤의 새끼 — 막 눌렀어도 아직
  plant(pup({ b: day0 - 4 })); run(60);
  S.dirty = S.hand = false; told.length = 0;
  press(); slow(); out.fourth = mineNow();
  // 자정이 지남 — 다섯째 밤. 마지막 손놀림이 10초 넘었으면 그대로
  wall += DAY; now += 10001; run(3); slow(); out.idle = { ...mineNow(), day: B.today() - day0 };
  // 막 눌렀어도 — 열린 창 · 놀이 판(청하기 카드) · 밀린 창 · 숨긴 동물이면 그대로
  press(); out.acted = now - S.actT < 10000;
  const keep = { modal: UI.modalOpen, play: UI.playBusy };
  UI.modalOpen = () => true; slow(); out.modal = mineNow(); UI.modalOpen = keep.modal;
  UI.playBusy = () => true; slow(); out.play = mineNow(); UI.playBusy = keep.play;
  g.state.BRIDGE.status = () => 'moved'; slow(); out.moved = mineNow();
  delete g.state.BRIDGE.status;
  // 옷장에서 숨긴 바로 뒤(다음 프레임이 동물을 치우기 앞)에도
  S.save.pet.out = 0; P.petChanged(); slow(); out.hidden = mineNow(); run(3); slow();
  plant({ ...S.save.pet, out: 1 }); run(3);
  // 이제 — 걸쇠 · 첫 글자 · 알림 · 대화창 한 줄(조용히) · 반짝임 열여섯 · 하트 · 날 넘김 표시
  const fx = S.fx.length; slow(); out.fx = S.fx.length - fx;
  out.grew = mineNow(); out.hearts = hearts(); out.fresh = freshOf('me');
  // 더 눌러도 · 시계가 하루 뒤로 가도 다시 없다
  for (let i = 0; i < 4; i++) { now += 6000; press(); run(2); slow(); }
  wall -= 2 * DAY; now += 6000; press(); slow(); out.after = mineNow();
  return out;
"""

_NOW = r"""
  const out = {};
  start(); g.stand(20, 17);
  plant(pup()); run(60);
  S.dirty = S.hand = false; told.length = 0;
  const fx = S.fx.length, grew = P.growNow(); out.fx = S.fx.length - fx;
  out.grew = { grew, ...mineNow() }; out.hearts = hearts();
  out.again = [P.growNow(), mineNow().toasts];
  return out;
"""

_TAKEN = r"""
  const out = {};
  start(); g.stand(20, 17);
  plant(pup({ b: day0 - 5 })); run(60);
  told.length = 0; full();
  // 다른 창에서 이미 자란 판 — 모습만 바뀐다
  const fx = S.fx.length; plant(pup({ b: day0 - 5, g: 1 })); run(3);
  press(); slow(); out.other = { fx: S.fx.length - fx, ...mineNow(), hearts: hearts() };
  // 다른 창의 판이 아직 새끼면 여기서 한 번 자란다
  plant(pup({ b: day0 - 5 })); run(3);
  now += 6000; press(); slow(); out.again = mineNow();
  return out;
"""

_PEER = r"""
  const out = {};
  start(); plant(pup({ g: 1 }));
  g.stand(20, 17); S.me.dir = 0;
  const code = (kind, baby, n) => {
    const a = [null, null]; a[kind] = one({ n, g: baby ? 0 : 1 });
    return R.encPet({ k: kind, out: 1, a });
  };
  const dog = [code(0, 0, '보리'), code(0, 1, '보리')];
  const cat = [code(1, 0, '나비'), code(1, 1, '나비')];
  // 그 사람의 새 글 — 앞 하트가 다 사라진 뒤 받고, 받은 때 생긴 반짝임 수와 다음 프레임의 하트 수
  const see = (by, pt, more = {}) => {
    now += 2000; run(2); const f = S.fx.length;
    g.peer(by, g.presOf(g.save(), { ...at(23, 18), pt, ...more }));
    return { fx: S.fx.length - f, hearts: hearts() };
  };
  run(60);
  // 처음 본 새끼 → 다 자람 → 되풀이 — 첫 바뀜만. 카드 다시 채우기는 처음 볼 때는 없다
  out.first = see('kid', dog[1]); run(60); out.freshFirst = freshOf('p-kid');
  out.grew = see('kid', dog[0]); run(3); out.freshGrew = freshOf('p-kid');
  out.flips = [dog[1], dog[0], dog[1], dog[0]].map((pt) => see('kid', pt));
  // 다른 종류 — 다 자란 개에서 새끼 고양이로 바꾼 것은 자란 것이 아니다. 고양이가 자라면 한 번
  out.swap = see('kid', cat[1]); run(30);
  out.cat = see('kid', cat[0]);
  out.catAgain = [see('kid', cat[1]), see('kid', cat[0])];
  // 새끼 개에서 다 자란 고양이로 바꾼 것도 자란 것이 아니다(다른 사람)
  see('mix', dog[1], at(26, 18)); run(30); out.mix = see('mix', cat[0], at(26, 18));
  // 나갔다 다시 온 사람 — 새로 본 사람이다
  g.leave('kid'); run(3); out.back = see('kid', dog[1]); run(60);
  out.backGrew = see('kid', dog[0]);
  // 처음 볼 때 이미 다 자란 동물 · 다른 장면(제 농장)에서 자라 온 동물
  out.late = see('late', dog[0], at(25, 18));
  see('far', dog[1], { sc: 'f:far' }); run(30);
  out.far = see('far', dog[0], { sc: 'f:far' });
  out.farHere = see('far', dog[0], at(21, 18)); run(30);
  out.farDrawn = !!P.petSpot('p-far');
  // 막은 사람 — 모습만 바뀐다(카드의 부르는 이름에서 「아기」 가 빠짐)
  see('bad', cat[1], at(18, 18)); run(60); Dm.block('bad', 'bad');
  out.blocked = see('bad', cat[0], at(18, 18)); run(3);
  out.blockedCard = P.petCard('p-bad').head;
  return out;
"""

_GATE = r"""
  const out = {};
  start(); g.stand(20, 17);
  plant(pup({ b: day0 - 9 })); run(60);
  S.dirty = S.hand = false; told.length = 0;
  const fx = S.fx.length; press(); slow();
  out.slow = { fx: S.fx.length - fx, ...mineNow() };
  out.now = [P.growNow(), mineNow()];
  return out;
"""


def _play(body: str, what: str, root: Path = GAME_DIR) -> Any:
    urls = {name: (root / path).as_uri() for name, path in GROW_FILES.items()}
    prelude = "const { UI } = g;\n" + _PETS + _TOOLS
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{prelude}\n{body}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}), timeout=180)


@pytest.fixture(scope="module")
def own() -> Any:
    return _play(_OWN, "village pet grows")


@pytest.fixture(scope="module")
def peer() -> Any:
    return _play(_PEER, "village pet grows next door")


def _still(got: dict[str, Any], head: str = "C") -> bool:
    """걸쇠 0 · 보내는 첫 글자 그대로 · 알림 · 대화창 줄 0."""
    return bool(got["g"] == 0 and got["head"] == head and got["toasts"] == 0 and got["lines"] == [])


def test_four_nights_is_still_a_baby(own: Any) -> None:
    """넷째 밤은 막 눌렀어도 새끼다."""
    assert _still(own["fourth"])
    assert own["fourth"]["dirty"] is False


def test_the_fifth_night_waits_for_someone_watching(own: Any) -> None:
    """자정이 지나도 마지막 손놀림이 10초 넘었으면 새끼 그대로다."""
    assert own["idle"]["day"] == 1
    assert _still(own["idle"])


@pytest.mark.parametrize("why", ["modal", "play", "moved", "hidden"])
def test_nothing_grows_behind_a_window_or_out_of_sight(own: Any, why: str) -> None:
    """열린 창 · 놀이 판(청하기 카드) · 밀린 창 · 숨긴 동물(보내는 글 없음) — 막 눌렀어도
    그대로다."""
    assert own["acted"] is True
    assert _still(own[why], "" if why == "hidden" else "C")


def test_a_watched_pet_grows_once_with_a_sparkle(own: Any) -> None:
    """걸쇠가 서고 보내는 첫 글자가 다 자람(C → A), 반짝임 열여섯 · 하트 · 알림 한 번 ·
    대화창 한 줄(조용히 — 화면 읽기 자리는 알림 칸 몫). 띄운 카드는 다시 채운다."""
    grew = own["grew"]
    assert grew["g"] == 1 and grew["head"] == "A"
    assert grew["toasts"] == 1 and grew["lines"] == [[GROWN, True]]
    assert own["fx"] == 16 and own["hearts"] == 1
    assert own["fresh"] == 1


def test_growing_by_itself_is_not_a_hand_change(own: Any) -> None:
    """날 넘김 표시 — 적을 것은 있지만 사람이 손댄 것이 아니다(열어만 둔 PC 가 다른 PC 의
    판을 덮지 않게)."""
    assert own["grew"]["dirty"] is True and own["grew"]["hand"] is False


def test_it_grows_only_once(own: Any) -> None:
    """더 눌러도 · 시계가 하루 뒤로 가도 다시 없고 다 자란 그대로다."""
    after = own["after"]
    assert after["g"] == 1 and after["head"] == "A"
    assert after["toasts"] == 1 and len(after["lines"]) == 1


def test_growing_now_shows_the_same_moment_by_hand() -> None:
    """「기다리지 않고 다 자라게」 — 같은 순간이 보이고 사람이 손댄 것으로 적는다. 두 번째는
    아무 일 없다."""
    got = _play(_NOW, "village pet grows now")
    grew = got["grew"]
    assert grew["grew"] is True and grew["g"] == 1 and grew["head"] == "A"
    assert grew["toasts"] == 1 and grew["lines"] == [[GROWN, True]] and grew["hand"] is True
    assert got["fx"] == 16 and got["hearts"] == 1
    assert got["again"] == [False, 1]


def test_a_grown_save_from_another_window_changes_only_the_look() -> None:
    """다른 창에서 이미 자란 판을 받으면 반짝임 · 하트 · 알림 없이 모습만. 받은 판이 새끼면
    여기서 한 번."""
    got = _play(_TAKEN, "village pet grows taken")
    other = got["other"]
    assert other["g"] == 1 and other["head"] == "A"
    assert other["fx"] == 0 and other["hearts"] == 0 and other["toasts"] == 0
    assert got["again"]["g"] == 1 and got["again"]["toasts"] == 1


def test_a_neighbour_grows_once_with_a_sparkle(peer: Any) -> None:
    """처음 본 새끼는 그냥 서고, 새끼 → 다 자람에 반짝임 열여섯과 하트. 그 동물의 카드는
    모습이 바뀐 때만 다시 채운다."""
    assert peer["first"] == NONE and peer["freshFirst"] == 0
    assert peer["grew"] == ONCE and peer["freshGrew"] == 1


def test_flipping_the_first_letter_draws_nothing_more(peer: Any) -> None:
    """한 사람의 첫 글자를 되풀이 바꿔 보내도 둘째부터는 없다."""
    assert peer["flips"] == [NONE] * 4


def test_each_kind_grows_once_and_a_swap_is_not_growing(peer: Any) -> None:
    """다 자란 개 → 새끼 고양이 · 새끼 개 → 다 자란 고양이는 자란 것이 아니다. 고양이가
    자라면 한 번 더 — 종류마다 한 번."""
    assert peer["swap"] == NONE
    assert peer["cat"] == ONCE
    assert peer["catAgain"] == [NONE] * 2
    assert peer["mix"] == NONE


def test_someone_who_left_and_came_back_is_new(peer: Any) -> None:
    """나갔다 다시 온 사람 — 처음 볼 때는 그냥 서고, 다시 자라면 보인다."""
    assert peer["back"] == NONE
    assert peer["backGrew"] == ONCE


def test_first_sight_and_other_scenes_show_no_moment(peer: Any) -> None:
    """처음 볼 때 이미 다 자란 동물 · 다른 장면에서 자란 동물은 다 자란 모습만."""
    assert peer["late"] == NONE
    assert peer["far"] == NONE and peer["farHere"] == NONE
    assert peer["farDrawn"] is True


def test_a_blocked_owner_only_changes_the_look(peer: Any) -> None:
    """막은 사람의 동물 — 반짝임 · 하트 없이 모습만(카드의 부르는 이름에서 「아기」 가 빠짐)."""
    assert peer["blocked"] == NONE
    assert peer["blockedCard"] == "bad네 고양이"


def _shut(tmp_path: Path) -> Path:
    root = tmp_path / "village"
    shutil.copytree(GAME_DIR, root)
    gate = root / "rules" / "open.js"
    shut, count = re.subn(r"\bgrow: 1", "grow: 0", gate.read_text(encoding="utf-8"))
    assert count == 1
    gate.write_text(shut, encoding="utf-8")
    return root


def test_a_shut_grow_gate_never_grows(tmp_path: Path) -> None:
    """자라기 문을 닫은 사본 — 아흐레 된 새끼도 다 자란 모습으로만 보내고, 저절로도 손으로도
    걸쇠를 세우지 않는다(다시 열면 이어진다). 알림 · 반짝임 · 저장 표시 없음."""
    got = _play(_GATE, "village pet grow gate shut", _shut(tmp_path))
    slow = got["slow"]
    assert _still(slow, "A") and slow["fx"] == 0
    assert slow["dirty"] is False
    grew, after = got["now"]
    assert grew is False and after["g"] == 0 and after["toasts"] == 0
