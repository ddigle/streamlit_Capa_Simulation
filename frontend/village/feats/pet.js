// Purpose: 텃밭마을 강아지 · 고양이 이음 — 데려온 동물이 나와 이웃 곁을 따라 걷고 멈추면 곁에 서 앉고 엎드리게 하고(자리는 화면마다 주인 자리만 보고 같은 셈), 내 동물 글(pt) · 돌본 동작(pa)을 보내고 이웃 것을 받아 그리며, 밥 주기 · 다 자라게 하기 동작을 내보낸다.
import { today } from '../base.js';
import { OPEN } from '../rules/open.js';
import { S, V, addPart } from '../state.js';
import { blockedIn, everyoneHere, onExit } from '../scenes.js';
import { addPres } from '../net.js';
import { markDirty } from '../draw.js';
import { spotsOf } from './sit.js';
import { decPa, decPet, encPet, fedToday, feedPet, growPet, isBaby, PET_GROW, petNew, petOf, petPose, petStep, STILL } from '../rules/pet.js';
import { buildPets, petBox, petShade, petSprite, petTurn, PET_CELL } from '../art/pets.js';

// 내가 보내고 그리는 동물 글 — 저장을 읽은 뒤 · 다른 판을 받은 뒤 · 바뀐 때만 짓는다(빈 글이면 동물 없음 · 숨김). 그리는 모습도 이 글을 푼 것이라 이웃 화면과 같다
let mine = '';
// 이 장면에 보이는 동물 — 열쇠는 'me' 나 이웃의 peer. { code 받은 글, look 푼 것, st 따라가기 셈(rules/pet.js), dir 보는 쪽, pose · fr 그릴 자세와 장 }
const PETS = new Map();
// 쉬러 가는 걸음이 이만큼(점) 안이면 보는 쪽을 안 바꾼다 — 걷던 거리 18 에서 쉬는 거리 21 로 1 ~ 3점 물러날 때 깜빡 뒤를 보지 않게
const SETTLE = 6;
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
const dirOf = (dx, dy) => (Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 2 : 3) : dy < 0 ? 1 : 0);

// 발 점이 설 수 있는 칸인가 — 막힌 칸 · 출구 칸은 안 된다
function freeHere(x, y) { const sc = S.scene, tx = Math.floor(x / 16), ty = Math.floor((y - 4) / 16); return !blockedIn(sc, tx, ty) && !onExit(sc, tx, ty); }

// 한 마리 한 걸음 — o 는 그 사람이 그려진 발 점(이웃은 따라 그리는 자리, 자리에 앉았으면 그 자리)과 자세, t 는 받은 · 보낸 자리 그대로(쉬는 자리는 이것으로만
// 셈해 어느 화면이나 같다). 셈은 rules/pet.js 가 하고 여기서는 보는 쪽 · 자세 · 장만 고른다
function stepOne(k, code, o, t, dt, now) {
  let q = PETS.get(k);
  if (!q || q.code !== code) {
    const look = decPet(code); if (!look) { PETS.delete(k); return; }
    if (!q) PETS.set(k, (q = { st: null, dir: t.d, pose: 'stand', fr: 0 }));
    q.code = code; q.look = look;
  }
  q.live = true;
  const was = q.st, bx = was ? was.x : 0, by = was ? was.y : 0;
  const st = (q.st = was ? petStep(was, S.sceneKey, o, t, dt, freeHere) : petNew(S.sceneKey, o, t, freeHere));
  if (st.v > 6) {
    // 걷는 동안은 움직인 쪽. 멈춘 뒤 쉬는 자리로 맞추는 짧은 걸음에서는 돌아서지 않는다
    const far = st.still < STILL || Math.hypot(st.spot[0] - st.x, st.spot[1] - st.y) > SETTLE;
    if (was && far && (st.x !== bx || st.y !== by)) q.dir = dirOf(st.x - bx, st.y - by);
  } else if (st.still >= STILL) q.dir = st.at.d; // 쉬는 동안은 주인이 보는 쪽(몸만 돌린 것은 TURN 초 뒤에 따라온다)
  q.pose = petPose(st, !!o.po);
  q.fr = q.pose === 'walk' ? GAIT[Math.floor(now / 111) % 4] : q.pose === 'sit' && !calm.matches ? Math.floor(now / 250) % 2 : 0;
}
// 프레임마다 — 굽기 몫을 다시 채우고, 이 장면의 나와 이웃의 동물을 한 걸음씩. 장면을 떠난 사람의 동물은 버린다(돌아오면 곁에 새로 선다)
function frame(dt, now) {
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
  }
}

// ---- 동작 — 바퀴 5 의 옷장 · 동물 카드가 부른다 --------------------------------------
// 동물 모습이 바뀐 뒤(데려옴 · 바꿈 · 숨김 · 옷 · 자람) — 보내고 그릴 글을 다시 짓는다
export function petChanged() { mine = myCode(); }
// 오늘 밥을 줄 수 있나 — 밥 문이 열렸고 데리고 있는 동물이 오늘(실제 날) 아직 안 먹었으면
export function canFeed() { const one = myOne(); return !!OPEN.feed && !!one && !fedToday(one, today()); }
// 밥 주기 — 오늘 날을 적고(사람이 한 일이라 markDirty) 이웃에게 밥 동작을 한 번 보낸다. 줬으면 참
export function feedNow() {
  const one = myOne(); if (!OPEN.feed || !one || !feedPet(one, today())) return false;
  markDirty(); act = { i: ++actN, k: 1 }; return true;
}
// 기다리지 않고 다 자라게 — 새끼의 걸쇠를 세운다(되돌릴 수 없고 공짜). 사람이 누른 것이라 markDirty. 자랐으면 참
export function growNow() {
  const one = myOne(); if (!OPEN.grow || !one || !isBaby(one)) return false;
  growPet(one, one.b + PET_GROW); markDirty(); petChanged(); return true;
}

// 입구가 저장을 읽고 창을 세운 뒤, 첫 장면에 들고 첫 보냄이 나가기 앞에 한 번 부른다 — 기본 모습을 미리 굽고 보냄 칸과 장면 부품을 건다
export function petInit() {
  calm = matchMedia('(prefers-reduced-motion: reduce)');
  buildPets(); mine = myCode();
  // 받는 쪽은 꼴만 본다 — 풀리지 않는 글(첫 글자 · ':' · 길이)은 동물 없음. 새끼인지는 주인이 정해 싣은 그대로다
  addPres('pt', { put: () => mine, take: (raw) => (decPet(raw) ? raw : null) });
  // 돌본 동작 — 한 번도 안 했으면 칸이 없다. 받는 쪽은 모르는 칸 · 모르는 동작이 있으면 통째로 버린다
  addPres('pa', { put: () => act, take: decPa });
  addPart({
    at: '*', frame, list,
    // 장면을 옮긴 때 — 앞 장면의 동물을 비운다. 내 새 자리를 알아야 놓으므로 다음 프레임에 곁에 새로 선다
    came: () => PETS.clear(),
    // 다른 판을 받은 때 — 글을 새 판에서 다시 짓고 내 동물은 곁에 새로 놓는다
    taken: () => { mine = myCode(); PETS.delete('me'); },
  });
}
