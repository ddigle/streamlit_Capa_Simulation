// Purpose: 텃밭마을 강아지 · 고양이 이음 — 데려온 동물이 나와 이웃 곁을 따라 걷고 멈추면 곁에 서 앉고 엎드리게 하고(자리는 화면마다 주인 자리만 보고 같은 셈), 내 동물 글(pt) · 돌본 동작(pa)을 보내고 이웃 것을 받아 그리며, 동물 누르기(동물 카드) · 쓰다듬기(하트 · 이름 — 막은 사람 것은 거름) · 새끼가 자라는 순간(내 것은 때가 되고 사람이 보고 있을 때, 이웃 것은 받은 글이 새끼에서 다 자람으로 바뀐 때 종류마다 한 번) · 하루 한 번 밥(카드 단추 — 밥그릇 앞에서 먹고 하트, 이웃 화면에도 같은 모습, 처음 본 사람 · 막은 사람 것은 거름)과 다 자라게 하기 동작을 내보낸다.
import { today } from '../base.js';
import { PAL, RAMP } from '../palette.js';
import { OPEN } from '../rules/open.js';
import { ctx, NET, S, UI, V, addPart } from '../state.js';
import { blockedIn, DIRV, everyoneHere, meTile, onExit } from '../scenes.js';
import { addPres, nameOf } from '../net.js';
import { burst, markDirty, markQuiet, movedAway } from '../draw.js';
import { around, faceTo, walkTo } from '../input.js';
import { isBlocked } from './dm.js';
import { spotsOf, standUp } from './sit.js';
import { canGrow, decPa, decPet, encPa, encPet, fedToday, feedPet, growPet, isBaby, newPet, PET_GROW, petDays, petNew, petOf, petPose, petStep, STILL, weekOf } from '../rules/pet.js';
import { buildPets, DISH, dishAt, dishBack, dishFront, heartSprite, petBox, petShade, petSprite, petTurn, PET_CELL } from '../art/pets.js';

// 내가 보내고 그리는 동물 글 — 저장을 읽은 뒤 · 다른 판을 받은 뒤 · 바뀐 때만 짓는다(빈 글이면 동물 없음 · 숨김). 그리는 모습도 이 글을 푼 것이라 이웃 화면과 같다
let mine = '';
// 이 장면에 보이는 동물 — 열쇠는 'me' 나 이웃의 peer. { code 받은 글, look 푼 것, st 따라가기 셈(rules/pet.js), dir 보는 쪽, mx · my 보는 쪽을 가르는
// 요즘 움직임, pose · fr 그릴 자세와 장 }
const PETS = new Map();
// 쉬러 가는 걸음이 이만큼(점) 안이면 보는 쪽을 안 바꾼다 — 걷던 거리 18 에서 쉬는 거리 21 로 1 ~ 3점 물러날 때 깜빡 뒤를 보지 않게
const SETTLE = 6;
// 보는 쪽은 한 장의 걸음이 아니라 이 시간(초)으로 옅어지게 쌓은 움직임으로 가른다 — 대각선의 한 장 걸음은 소수 오차 · 발자국 계단(이웃은 정수로 받은
// 자리)으로 가로 · 세로가 프레임마다 엎치락뒤치락한다
const FACE_S = 0.08;
// 옆으로 돌아서려면 가로가 세로의 SIDE_IN 배를 넘어야 하고, 옆을 보다가도 SIDE_OUT 배 밑이면 위 · 아래로 — 대각선은 주인(input.js moveMe)처럼 위 · 아래를
// 보고, 두 문턱 사이에서는 보던 쪽 그대로라 되돌지 않는다
const SIDE_IN = 2, SIDE_OUT = 1.5;
// 걷는 장 차례 — 선 장 · 걸음 하나 · 선 장 · 걸음 둘(1초에 아홉 장), 앉아 흔드는 꼬리는 1초에 네 번
const GAIT = [0, 1, 0, 2];
let calm = { matches: false };
// 내가 마지막으로 한 돌봄 동작 — pa 칸 그대로({ i 번호, k: 1 밥 }). 번호는 도구 동작(ac)처럼 켠 뒤 1부터 센다
let act = null, actN = 0;

// 데리고 다니는 동물이 보일 모습 — 자라기 문(rules/open.js grow)이 닫히면 새끼도 다 자란 모습으로 그리고 보낸다(저장의 g 는 안 고친다)
function myCode() {
  const pet = S.save && S.save.pet, one = pet && petOf(pet); if (!one) return '';
  return encPet(OPEN.grow ? pet : { ...pet, a: pet.a.map((x, i) => (i === pet.k ? { ...one, g: 1 } : x)) });
}
// 지금 데리고 있는 하나 — 없으면 null
const myOne = () => petOf(S.save && S.save.pet);
// 쌓은 움직임 (mx, my) 로 고른 보는 쪽 — d 는 지금 보는 쪽
const faceOf = (d, mx, my) => (Math.abs(mx) > (d >= 2 ? SIDE_OUT : SIDE_IN) * Math.abs(my) ? (mx < 0 ? 2 : 3) : my < 0 ? 1 : 0);

// 발 점이 설 수 있는 칸인가 — 막힌 칸 · 출구 칸은 안 된다
function freeHere(x, y) { const sc = S.scene, tx = Math.floor(x / 16), ty = Math.floor((y - 4) / 16); return !blockedIn(sc, tx, ty) && !onExit(sc, tx, ty); }

// 한 마리 한 걸음 — o 는 그 사람이 그려진 발 점(이웃은 따라 그리는 자리, 자리에 앉았으면 그 자리)과 자세, t 는 받은 · 보낸 자리 그대로(쉬는 자리는 이것으로만
// 셈해 어느 화면이나 같다). 셈은 rules/pet.js 가 하고 여기서는 보는 쪽 · 자세 · 장만 고른다
function stepOne(k, code, o, t, dt, now) {
  let q = PETS.get(k);
  if (!q || q.code !== code) {
    const look = decPet(code); if (!look) { PETS.delete(k); return; }
    const was = !!q; if (!q) PETS.set(k, (q = { st: null, dir: t.d, mx: 0, my: 0, pose: 'stand', fr: 0 }));
    q.code = code; q.look = look;
    if (was && UI.petCardFresh) UI.petCardFresh(k); // 띄운 그 동물의 카드는 새 모습의 글로(자라서 「아기」 가 빠짐)
  }
  q.live = true;
  const was = q.st, bx = was ? was.x : 0, by = was ? was.y : 0;
  const st = (q.st = was ? petStep(was, S.sceneKey, o, t, dt, freeHere) : petNew(S.sceneKey, o, t, freeHere));
  if (st.v > 6) {
    // 걷는 동안은 쌓은 움직임의 쪽 — 걷기 시작한 첫 장부터 쌓아 곧바로 그 쪽을 본다. 멈춘 뒤 쉬는 자리로 맞추는 짧은 걸음에서는 돌아서지 않는다
    const far = st.still < STILL || Math.hypot(st.spot[0] - st.x, st.spot[1] - st.y) > SETTLE;
    if (was && far && (st.x !== bx || st.y !== by)) {
      const keep = Math.exp(-dt / FACE_S); q.mx = q.mx * keep + st.x - bx; q.my = q.my * keep + st.y - by;
      q.dir = faceOf(q.dir, q.mx, q.my);
    } else q.mx = q.my = 0;
  } else {
    // 서면(새로 놓이거나 멀리 튄 때도 걸음이 0) 쌓은 것을 비운다. 쉬는 동안은 주인이 보는 쪽(몸만 돌린 것은 TURN 초 뒤에 따라온다)
    q.mx = q.my = 0;
    if (st.still >= STILL) q.dir = st.at.d;
  }
  q.pose = petPose(st, !!o.po);
  q.fr = q.pose === 'walk' ? GAIT[Math.floor(now / 111) % 4] : q.pose === 'sit' && !calm.matches ? Math.floor(now / 250) % 2 : 0;
  if (q.eat) eating(k, q);
}
// 동물을 데려온 적 없는 사람에게 대화창에 한 번 적는 줄 — 켠 뒤 첫 프레임(들어올 때의 알림 줄 뒤)에. 화면 읽기 자리는 출석 도장 알림 몫이라 대화창에만
const HINT = '강아지나 고양이를 데려올 수 있어요 — 내 모습 → 반려';
let hint = false, told = false;
// 데려오기 문이 열렸고 두 칸이 다 비었고 아직 안 적었으면 — 적었다(hi)는 저장에만 두고 저장 표시는 안 한다(손대기 전에는 쓰지 않는다 · 다음 저장에 실린다)
function hintOnce() {
  const pet = S.save && S.save.pet;
  if (!OPEN.pet || !S.save || (pet && (pet.hi || pet.a.some((x) => x)))) return;
  UI.sys(HINT, true); told = true; markHi();
}
// 적었다는 표 — 다른 판을 받아 갈아 끼워도 이 화면에서 적었으면 다시 세운다(다음에 또 뜨지 않게)
function markHi() { if (!S.save.pet) S.save.pet = newPet(); S.save.pet.hi = 1; }
// 프레임마다 — 굽기 몫을 다시 채우고, 이 장면의 나와 이웃의 동물을 한 걸음씩. 장면을 떠난 사람의 동물은 버린다(돌아오면 곁에 새로 선다)
function frame(dt, now) {
  if (hint) { hint = false; hintOnce(); }
  petTurn();
  if (!S.scene || !S.save) return;
  for (const q of PETS.values()) q.live = false;
  const people = everyoneHere(), at = spotsOf(people);
  const go = (k, code, e) => {
    const o = at(e), p = e ? e.p : null;
    const t = p ? { x: p.x, y: p.y, d: p.d, stand: o.stand } : { x: Math.round(S.me.x), y: Math.round(S.me.y), d: S.me.dir, stand: o.stand };
    stepOne(k, code, { x: o.x, y: o.y0, po: o.po }, t, dt, now);
  };
  if (mine) go('me', mine, null);
  for (const e of people) if (e.p.pt) go(e.peer, e.p.pt, e);
  for (const [k, q] of PETS) if (!q.live) PETS.delete(k);
}
// 그릴 것 넣기 — 동물은 제 발 줄 바로 앞(같은 줄의 주인보다 앞). 화면 밖은 넣지 않는다. face 는 몸 가운데 — 그 앞에 선 나무 · 키 큰 가구가 사람 얼굴을
// 가릴 때처럼 옅어진다(draw.js hidesFace)
function list(L, shadows) {
  const { ox, oy, w, h } = PET_CELL;
  for (const q of PETS.values()) {
    const st = q.st; if (!st) continue;
    const x = Math.round(st.x) - ox, y = Math.round(st.y) - oy;
    if (x + w < V.camX - 4 || x > V.camX + V.vw + 4 || y + h < V.camY - 4 || y > V.camY + V.vh + 4) continue;
    const [rx, ry] = petShade(q.look, q.pose); shadows.push([st.x, st.y - 1, rx, ry]);
    L.push({ sy: st.y + 0.01, spr: petSprite(q.look, q.dir, q.fr, q.pose), x, y, face: [st.x, st.y, petBox(q.look).up / 2] });
    if (q.eat) dish(L, shadows, q);
  }
}

// ---- 누르기 · 쓰다듬기 · 동물 카드 -------------------------------------------------------
// 사람 · 쓸 거리 · 자리 뒤에 묻는다(input.js clickWorld 의 부품 차례) — 가게 앞에 선 동물이 가게 누르기를 막지 않는다. 누르면 동물 카드(ui.js 의 사람 카드 자리),
// Space 는 앞에 쓸 것이 아무것도 없을 때만 앞 칸의 동물, 없으면 곁의 내 동물을 쓰다듬는다. 동물 열쇠는 'me' 나 주인의 peer
const KINDS = ['강아지', '고양이'];
// 쓰다듬은 뒤 머리 위 하트 · 이름이 보이는 때(ms) · 보내는 쪽이 쉬는 때 · 받는 쪽이 한 사람의 동작을 하나만 보이는 때
const HEART_MS = 1600, NAME_MS = 2600, TOUCH_GAP = 1000, SEEN_GAP = 700;
// 하트가 떠오르는 높이(장면 점)
const HEART_UP = 8;
let touchT = -1e9;
// 쓰다듬은 동물 → 그때 · 사람(peer) → 마지막으로 보인 동작의 때 · 쓰다듬은 동물 → 이름표를 벌린 만큼 { rise 올림, aside 옆(장면 점) }(petSpread)
const shown = new Map(), heard = new Map(), lift = new Map();
const ownerOf = (k) => (k === 'me' ? null : NET.peers.get(k) || null);
// 막은 사람의 동물 — 그림은 그대로고, 이름 · 하트가 없고 카드에는 주인 카드만 선다
const shut = (k) => { const e = ownerOf(k); return !!e && isBlocked(e); };
const kindOf = (look) => (look.baby ? '아기 ' : '') + KINDS[look.kind];
// 부르는 이름 — 이름이 규칙 밖이면(받는 쪽이 비움) 종류 이름
const calledOf = (q) => q.look.name || kindOf(q.look);
const footOf = (q) => [Math.round(q.st.x), Math.round(q.st.y)];
const tileOf = (q) => { const [x, y] = footOf(q); return [Math.floor(x / 16), Math.floor((y - 4) / 16)]; };
// 그 점에 그려진 동물 — 누르기 상자(petBox)로 고르고, 겹치면 앞에 선(아래쪽) 동물
function pick(wx, wy) {
  let best = null, by = -1e9;
  for (const [k, q] of PETS) {
    if (!q.st) continue; const [x, y] = footOf(q), b = petBox(q.look);
    if (wx >= x + b.x && wx < x + b.x + b.w && wy >= y + b.y && wy < y + b.y + b.h && y >= by) { best = k; by = y; }
  }
  return best;
}
// 내 칸에서 n 칸 안인가(가로 · 세로 · 대각 — 가축 누르기와 같은 곁)
const near = (q, n = 1) => { const [tx, ty] = tileOf(q), [mx, my] = meTile(); return Math.max(Math.abs(tx - mx), Math.abs(ty - my)) <= n; };
// 쓰다듬는다 — 내 화면에는 곧바로 하트 · 이름, 이웃에게는 pa 한 번(남의 동물이면 그 주인 열쇠 o). 1초 안에 다시 하면 아무 일도 없다
function touch(k) {
  const q = PETS.get(k), now = performance.now(); if (!q || !q.st || shut(k) || now - touchT < TOUCH_GAP) return;
  const e = ownerOf(k); if (k !== 'me' && !e) return;
  touchT = now; if (e) faceTo(...tileOf(q)); // 내 동물 쪽으로는 돌지 않는다 — 돌면 쉬는 자리가 반대쪽으로 옮겨 간다
  act = encPa(e ? { i: ++actN, o: e.key } : { i: ++actN }); shown.set(k, now);
}
// 카드의 「쓰다듬기」 — 곁이면 바로(앉은 채로도), 멀면 일어서서 곁까지 걸어가 한다. 닿았을 때 그새 멀어졌으면 아무 일도 없다. 내 동물은 늘 곁이다
export function petTouch(k) {
  const q = PETS.get(k); if (!q || !q.st) return;
  if (k === 'me' || near(q)) { touch(k); return; }
  standUp(); walkTo(around(...tileOf(q), 1, 1), { run: () => { const p = PETS.get(k); if (p && p.st && near(p)) touch(k); } });
}
function press(wx, wy) { const k = pick(wx, wy); if (k === null) return false; UI.petCard(k); return true; }
// Space — 앞 칸에 선 동물(막은 사람 것은 빼고, 여럿이면 가까운 것), 없으면 두 칸 안의 내 동물
function space() {
  const [mx, my] = meTile(), [dx, dy] = DIRV[S.me.dir], fx = mx + dx, fy = my + dy;
  let best = null, gap = 1e9;
  for (const [k, q] of PETS) {
    if (!q.st || shut(k)) continue; const [tx, ty] = tileOf(q); if (tx !== fx || ty !== fy) continue;
    const [x, y] = footOf(q), d = Math.hypot(x - S.me.x, y - S.me.y); if (d < gap) { best = k; gap = d; }
  }
  const own = PETS.get('me'); if (best === null && own && own.st && near(own, 2)) best = 'me';
  if (best === null) return false;
  touch(best); return true;
}
// 이웃이 한 쓰다듬기 · 밥(pa) — 처음 본 사람의 지난 동작 · 막은 사람이 한 것 · 막은 사람의 동물에 한 것은 그리지 않는다. 밥(k: 1)은 그 사람의 동물이
// 먹는다(남의 주인 열쇠가 붙은 밥은 decPa 가 버린다). 쓰다듬기는 남의 동물이면 그 주인 열쇠로 이 장면의 동물을 찾는다(내 동물이면 'me'). 한 사람의
// 쓰다듬기는 0.7초에 하나, 동물 하나에 하트는 하나다
function seenPa(e, v, was, first) {
  if (!v || first || isBlocked(e)) return;
  if (v.k) { if (v.k === 1 && !v.o) eatStart(e.peer); return; }
  let k = e.peer;
  if (v.o) { k = v.o === S.sid ? 'me' : null; for (const p of NET.peers.values()) if (k === null && p.key === v.o && p.p) k = p.peer; }
  if (k === null || !PETS.has(k) || shut(k)) return;
  const now = performance.now(); if (now - (heard.get(e.peer) ?? -1e9) < SEEN_GAP) return;
  heard.set(e.peer, now); shown.set(k, now);
}
// 이름표 가운데의 장면 점 — 이름표 아래 끝이 그림에 안 닿는 높이(petBox 의 up)
const tagAt = (q) => { const [x, y] = footOf(q); return [x, y - petBox(q.look).up - (9 * V.dpr) / V.S]; };
// 이름이 보이는 동물인가 — 지난 것은 지운다(벌린 만큼도)
function alive(k, now) {
  const q = PETS.get(k), t0 = shown.get(k); if (q && q.st && now - t0 <= NAME_MS) return q;
  shown.delete(k); lift.delete(k); return null;
}
// 이름표 벌리기(draw.js spreadTags)가 사람 이름표를 다 놓은 뒤 부른다 — 보이는 동물 이름표마다 그 위로 하트가 다 떠오른 높이까지 더한 상자 하나로, 앞에 선(아래쪽)
// 동물부터 사람 이름표처럼 자리를 잡는다(place — 잡은 가운데 [x, y], 캔버스 점). 상자는 하트가 사라진 뒤에도 같아 이름이 내려앉지 않는다. 벌린 만큼은 lift 에
// 두고 처음 뜬 때는 곧바로 · 그 뒤로는 서서히 옮긴다(glide). box 는 이름표 상자(draw.js tagBox — 글꼴은 부르는 쪽이 맞춰 둠). 막은 사람의 것은 자리도 없다
export function petSpread(box, place, glide) {
  if (!shown.size) return;
  const now = performance.now(), spr = heartSprite(), w = spr.width * V.S, up = 2 * V.dpr + (spr.height + HEART_UP) * V.S, list = [];
  for (const k of [...shown.keys()]) {
    const q = alive(k, now); if (!q || shut(k)) continue;
    const b = box(calledOf(q), ...tagAt(q)); if (b) list.push([k, b]);
  }
  for (const [k, b] of list.sort((p, q) => q[1].y - p[1].y)) {
    const all = { x: b.x, y: b.y - up / 2, w: Math.max(b.w, w), h: b.h + up }, [x, y] = place(all), m = lift.get(k) || {};
    lift.set(k, { rise: glide(m.rise, y === all.y ? 0 : (b.rawY - y - up / 2) / V.S), aside: glide(m.aside, x === all.x ? 0 : (x - b.rawX) / V.S) });
  }
}
// 쓰다듬은 동물의 이름표와 그 위 하트 — 화면 점으로 사람 이름표 뒤에 그린다(draw.js drawLabels 가 그 이름표 함수 — 그린 상자를 낸다 — 를 넘긴다). 자리는
// 이름표 벌리기가 옮긴 만큼(lift), 하트는 이름표 위에서 떠오르다 사라진다. 그릴 것이 없으면 캔버스를 건드리지 않는다
export function petTags(tag) {
  if (!shown.size) return;
  const now = performance.now(), d = V.dpr;
  for (const k of [...shown.keys()]) {
    const q = alive(k, now); if (!q || shut(k)) continue;
    const age = now - shown.get(k), [x, y] = tagAt(q), m = lift.get(k), b = tag(calledOf(q), x + (m ? m.aside : 0), y - (m ? m.rise : 0), PAL.nameTag, false);
    if (!b || age >= HEART_MS) continue;
    const spr = heartSprite(), f = age / HEART_MS, w = spr.width * V.S, h = spr.height * V.S;
    const top = Math.max(2 * d, b.y - b.h / 2 - 2 * d - h - f * HEART_UP * V.S);
    ctx.globalAlpha = f < 0.7 ? 1 : (1 - f) / 0.3; ctx.drawImage(spr, Math.round(b.x - w / 2), Math.round(top), w, h); ctx.globalAlpha = 1;
  }
}
// 카드를 세울 발 점 — 이 장면에 없으면 null(카드를 닫는다)
export function petSpot(k) { const q = PETS.get(k); if (!q || !q.st) return null; const [x, y] = footOf(q); return { x, y }; }
// 동물 카드의 글과 단추 — { head, line, acts: [[표지, 글, 하는 일, 끈 까닭]] }. 부르는 이름은 받은(내 것은 보내는) 글 그대로라 새끼면 「아기 …」, 자라기 문이
// 닫히면 다 자란 이름이다. 내 동물: 「콩이 · 내 아기 강아지」 · 함께한 날 · 쓰다듬기 · 밥 주기(오늘 먹었으면 흐린 단추와 「수요일 밥은 먹었어요」 — 안 준 날은
// 처음 데려온 날과 같은 글 · 같은 단추) · 꾸미기. 남의 동물: 「콩이 · 보리네 고양이」 · 쓰다듬기 · 주인 카드. 막은 사람의 동물: 「보리네 고양이」 · 주인 카드
export function petCard(k) {
  const q = PETS.get(k); if (!q || !q.st) return null;
  const kind = kindOf(q.look), e = ownerOf(k);
  if (k === 'me') {
    const one = myOne(), d = today(), n = one ? petDays(one, d) : 0, acts = [['pet', '쓰다듬기', () => petTouch(k)]];
    if (OPEN.feed && one) acts.push(['feed', '밥 주기', feedNow, fedToday(one, d) ? weekOf(d) + ' 밥은 먹었어요' : '']);
    // 꾸미기는 옷장 「반려」 갈래와 같은 조건 — 데려온 동물이 있으면 pet 문이 닫혀도 선다(문은 데려오는 자리만 닫는다)
    if (OPEN.pet || one) acts.push(['dress', '꾸미기', () => UI.avatar('pet')]);
    return { head: calledOf(q) + ' · 내 ' + kind, line: n ? '함께한 지 ' + n + '일째' : '', acts };
  }
  if (!e) return null;
  const owner = nameOf(e), card = ['owner', owner + ' 카드', () => UI.card(k, 'stage')];
  if (shut(k)) return { head: owner + '네 ' + kind, line: '', acts: [card] };
  return { head: calledOf(q) + ' · ' + owner + '네 ' + kind, line: '', acts: [['pet', '쓰다듬기', () => petTouch(k)], card] };
}

// ---- 밥 먹는 모습 ------------------------------------------------------------------
// 밥을 주면 그 동물이 옆을 보고 코앞에 놓인 그릇에서 고개를 까딱이며 먹다가, 그릇이 사라지고 하트 · 이름(쓰다듬기와 같은 그림)이 뜬다. 새 타이머 없이
// 시작한 때(q.eat.t)를 그리기 돌림이 본다. 먹는 때(ms) · 까딱이는 한 장의 때(ms)
const EAT_MS = 2500, BITE_MS = 250;
// 그릇이 설 수 있는 자리 — 빈 칸이고, 주인 다리 · 신(발 점에서 양옆 LEGS 점)에 안 걸린다. 걸리는 것은 동물이 주인 옆 줄에 쉬어 그릇 위 끝이 주인 발 줄
// 위로 오고 그릇 앞면이 주인 앞에 그려질 때뿐이다 — 쉬는 거리 21 · 14 의 동물이 주인 쪽을 보면 그릇이 주인 발치(6 · −1점)에 서서 다리가 그릇 안에 선
// 것처럼 보이므로 그 쪽은 못 쓴다. 곧바로 아래(그릇 위 끝이 주인 발 줄) · 위(주인이 그릇 앞)에 쉰 동물의 그릇은 쓴다
const LEGS = 6;
// 먹기 시작 — 그 동물이 이 장면에 서 있고 먹는 중이 아니면. 주인 반대쪽을 보고(곧바로 위 · 아래면 오른쪽), 그 그릇 자리를 못 쓰면 다른 쪽을 본다. 두 쪽 다
// 못 쓰면(벽 · 가구 곁에서 주인 반대쪽이 막힘) 그릇 없이 다 먹은 때의 하트 · 이름만 뜬다 — 따라가는 중이면 먹다 끊긴 때처럼 아무것도 없다(따라가기 셈은 그대로).
// 쪽은 받은 · 보낸 자리로 셈한 쉬는 자리(st.spot)와 주인 자리(st.at)로만 정해 어느 화면이나 같다. 한 마리의 밥은 먹는 동안 또 안 받는다
function eatStart(k) {
  const q = PETS.get(k), st = q && q.st; if (!st || q.eat || shut(k)) return;
  const [x, y] = st.spot, side = y >= st.at.y && y + 1 - DISH.oy < st.at.y;
  const fits = (w) => { const cx = x + dishAt(q.look, w)[0]; return freeHere(cx, y + 1) && !(side && Math.abs(cx - st.at.x) < DISH.ox + LEGS); };
  let way = x >= st.at.x ? 1 : -1; if (!fits(way)) way = -way;
  if (fits(way)) q.eat = { t: performance.now(), way };
  else if (st.v <= 6 && st.still >= STILL) shown.set(k, performance.now());
}
// 먹는 동안 프레임마다 — 주인이 걷기 시작하거나(동물이 따라 움직임) 막은 사람의 것이 되면 그 자리에서 끝낸다(따라가기 셈은 그대로라 곧 따라온다).
// 다 먹으면 그릇을 걷고 하트 · 이름. 먹는 동안은 옆모습 먹는 장 둘을 번갈아(움직임을 줄인 화면은 한 장)
function eating(k, q) {
  const st = q.st, age = performance.now() - q.eat.t;
  if (st.v > 6 || st.still < STILL || shut(k)) { q.eat = null; return; }
  if (age >= EAT_MS) { q.eat = null; shown.set(k, performance.now()); return; }
  q.pose = 'eat'; q.dir = q.eat.way > 0 ? 3 : 2; q.fr = calm.matches ? 0 : Math.floor(age / BITE_MS) % 2;
}
// 먹는 동안의 그릇 — 동물 뒤(sy − 0.2)에 그릇 안쪽과 밥, 앞(sy + 0.2)에 그릇 앞면이라 숙인 주둥이가 그 사이로 든다. 밥은 가득 → 반 → 빔
function dish(L, shadows, q) {
  const [fx, fy] = footOf(q), [dx, dy] = dishAt(q.look, q.eat.way), x = fx + dx, y = fy + dy, sy = q.st.y + 0.01;
  const food = 2 - Math.min(2, Math.floor(((performance.now() - q.eat.t) * 3) / EAT_MS)), at = { x: x - DISH.ox, y: y - DISH.oy };
  shadows.push([x, y - 1, ...DISH.shade]);
  L.push({ sy: sy - 0.2, spr: dishBack(food), ...at }, { sy: sy + 0.2, spr: dishFront(), ...at });
}

// ---- 자라는 순간 ------------------------------------------------------------------
// 때가 돼도 곧바로 바꾸지 않는다 — 사람이 보고 있을 때 내 눈앞에서 자란다. 보고 있다: 마지막 손놀림이 이만큼(ms) 안(S.actT 는 5초에 한 번만 적히니 실제로는 5 ~ 10초)
const LOOK_MS = 10000;
// 반짝임 — 동물 둘레 여덟 자리에서 둘씩 튄다(화단 · 출석 도장과 같은 불꽃, 색은 있는 것)
const SPARK = [PAL.gold, RAMP.blossom[2], RAMP.coin[3]];
function sparkle(q) {
  const [x, y] = footOf(q);
  for (let i = 0; i < 8; i++) { const a = (i * Math.PI) / 4; burst(x + Math.cos(a) * 11, y - 9 + Math.sin(a) * 8, SPARK[i % 3], 2, true); }
}
// 그 동물 둘레에 반짝임과 하트(이름) — 이 장면에 없으면 아무것도 안 그린다
function moment(k) { const q = PETS.get(k); if (!q || !q.st) return; sparkle(q); shown.set(k, performance.now()); }
// 내 동물이 다 자랐다 — 보낼 글을 다시 짓고, 반짝임 · 하트와 알림 한 번 · 대화창 한 줄(이름 뒤에 조사를 붙이지 않는다 — 받침이 저마다다).
// 알림 칸이 화면 읽기 자리라 대화창 줄은 조용히
function grown(one) {
  petChanged(); moment('me');
  const m = one.n + ' · 다 자랐어요'; UI.toast(m); UI.sys(m, true);
}
// 0.5초마다 — 자라기 문이 열렸고 데리고 나와 이 장면에 서 있는 새끼가 때가 됐으면, 사람이 보고 있고 먹는 중이 아니고 열린 창 · 놀이 판 · 청하기
// 카드가 없고 밀린 창이 아닐 때 걸쇠를 세운다. 사람이 손댄 것이 아니라 날 넘김 표시(markQuiet — 열어만 둔 PC 가 다른 PC 의 판을 덮지 않게)
function slow(now) {
  const pet = S.save && S.save.pet, one = petOf(pet), q = PETS.get('me'), d = today();
  if (!OPEN.grow || !one || !pet.out || !q || !q.st || !canGrow(one, d)) return;
  if (now - S.actT >= LOOK_MS || q.eat || UI.modalOpen() || (UI.playBusy && UI.playBusy()) || movedAway()) return;
  growPet(one, d); markQuiet(); grown(one);
}
// 이웃 동물이 자란 순간 — 받은 글이 같은 종류의 새끼에서 다 자람으로 바뀐 때 그 동물 둘레에 반짝임 · 하트. 따로 오는 칸은 없다. 처음 본 글(앞 글 없음)은 다 자란
// 모습만, 막은 사람 것은 모습만 바뀐다. 한 사람의 이 순간은 그 사람이 내 화면에 있는 동안 종류마다 한 번(첫 글자를 되풀이 바꿔 보내도 쏟아지지 않게) —
// 사람(NET.peers 의 물건)이 떠나면 함께 잊는다
const grewOf = new WeakMap();
function seenPt(e, v, was) {
  if (!v || !was || isBlocked(e)) return;
  const a = decPet(was), b = decPet(v); if (!a || !b || !a.baby || b.baby || a.kind !== b.kind) return;
  const done = grewOf.get(e) || 0, bit = 1 << b.kind; if (done & bit) return;
  grewOf.set(e, done | bit); moment(e.peer);
}

// ---- 동작 — 바퀴 5 의 옷장 · 동물 카드가 부른다 --------------------------------------
// 동물 모습이 바뀐 뒤(데려옴 · 바꿈 · 숨김 · 옷 · 자람) — 보내고 그릴 글을 다시 짓는다
export function petChanged() { mine = myCode(); }
// 오늘 밥을 줄 수 있나 — 밥 문이 열렸고 데리고 있는 동물이 오늘(실제 날) 아직 안 먹었으면
export function canFeed() { const one = myOne(); return !!OPEN.feed && !!one && !fedToday(one, today()); }
// 밥 주기 — 오늘 날을 적고(사람이 한 일이라 markDirty) 이웃에게 밥 동작을 한 번 보내며, 데리고 나와 이 장면에 서 있으면 내 화면에서도 먹는다. 줬으면 참
export function feedNow() {
  const one = myOne(); if (!OPEN.feed || !one || !feedPet(one, today())) return false;
  markDirty(); act = encPa({ i: ++actN, k: 1 }); eatStart('me'); return true;
}
// 기다리지 않고 다 자라게 — 새끼의 걸쇠를 세운다(되돌릴 수 없고 공짜). 사람이 누른 것이라 markDirty. 저절로 자랄 때와 같은 순간이 보인다. 자랐으면 참
export function growNow() {
  const one = myOne(); if (!OPEN.grow || !one || !isBaby(one)) return false;
  growPet(one, one.b + PET_GROW); markDirty(); grown(one); return true;
}

// 입구가 저장을 읽고 창을 세운 뒤, 첫 장면에 들고 첫 보냄이 나가기 앞에 한 번 부른다 — 기본 모습을 미리 굽고 보냄 칸과 장면 부품을 건다
export function petInit() {
  calm = matchMedia('(prefers-reduced-motion: reduce)');
  buildPets(); mine = myCode(); hint = true;
  // 받는 쪽은 꼴만 본다 — 풀리지 않는 글(첫 글자 · ':' · 길이)은 동물 없음. 새끼인지는 주인이 정해 싣은 그대로다(받는 쪽이 제 시계로 세지 않는다)
  addPres('pt', { put: () => mine, take: (raw) => (decPet(raw) ? raw : null), seen: seenPt });
  // 돌본 동작 — 한 번도 안 했으면 칸이 없다. 받는 쪽은 모르는 칸 · 모르는 동작이 있으면 통째로 버린다
  addPres('pa', { put: () => act, take: decPa, seen: seenPa });
  addPart({
    at: '*', frame, list, press, space, slow,
    hit: (wx, wy) => pick(wx, wy) !== null,
    // 장면을 옮긴 때 — 앞 장면의 동물과 하트를 비운다. 내 새 자리를 알아야 놓으므로 다음 프레임에 곁에 새로 선다
    came: () => { PETS.clear(); shown.clear(); lift.clear(); },
    // 다른 판을 받은 때 — 글을 새 판에서 다시 짓고 내 동물은 곁에 새로 놓는다(먹던 모습도 끊는다). 띄워 둔 동물 카드는 닫는다(옛 판의 이름 · 날 · 밥)
    taken: () => { mine = myCode(); PETS.delete('me'); UI.petCardShut(); if (told && S.save) markHi(); },
  });
}
