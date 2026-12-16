// Purpose: 반려동물 규칙 — 생김새 · 옷 표 · 이름 거름 · 이웃에게 보내는 글(pt) · 쓰다듬기와 밥(pa) · 저장 다시 맞추기 · 자라기(다섯 밤) · 하루 한 번 밥 · 주인 자국 따라가기와 쉬는 자리(순수 — DOM · 캔버스 · 다리 0, 오늘 · 흐른 시간 · 빈 칸은 부르는 쪽이 줌).
import { B64 } from '../base.js';

// ---- 표 — 번호가 곧 부호라 끝에만 덧붙인다 ---------------------------------------
export const PKINDS = Object.freeze(['개', '고양이']);
const FUR = Object.freeze(['크림', '황토', '갈색', '밤색', '회색', '까망', '하양', '주황']);
// 생김새 일곱 — 이 차례가 글자 자리의 차례다. 무늬 색은 털 색과 같은 색 표를 쓴다
export const PLOOK = Object.freeze({
  fur: FUR,
  pat: Object.freeze(['민무늬', '양말', '등 안장', '얼룩', '줄무늬', '밝은 배', '귀 · 발 · 꼬리', '얼굴 반쪽']),
  patc: FUR,
  ear: Object.freeze(['선 귀', '처진 귀', '접힌 귀', '큰 귀']),
  tail: Object.freeze(['말린 꼬리', '긴 꼬리', '짧은 꼬리', '복슬 꼬리']),
  eye: Object.freeze(['까만 눈', '노란 눈', '초록 눈', '파란 눈', '밤색 눈', '웃는 눈']),
  face: Object.freeze(['보통 얼굴', '도톰한 볼', '발그레한 볼', '다른 색 주둥이']),
});
// 옷 열둘 — slot 은 자리(0 모자 · 1 목 · 2 옷)이고 그 자리 안의 차례(1부터)가 글자다. 산 옷의 id 는 사람 꾸밈과 같은 목록(own)에 들고 두 종류가 함께 쓴다
export const PWEAR = Object.freeze([
  ['pet_h_ribbon', 0, '리본'], ['pet_h_straw', 0, '밀짚모자'], ['pet_h_wool', 0, '털모자'], ['pet_h_crown', 0, '작은 왕관'],
  ['pet_n_bell', 1, '방울 목걸이'], ['pet_n_bandana', 1, '목수건'], ['pet_n_bow', 1, '나비 넥타이'], ['pet_n_scarf', 1, '목도리'],
  ['pet_c_stripe', 2, '줄무늬 옷'], ['pet_c_knit', 2, '스웨터'], ['pet_c_rain', 2, '비옷'], ['pet_c_cape', 2, '망토'],
].map(([id, slot, n]) => Object.freeze({ id, slot, n })));
const LOOKS = Object.keys(PLOOK), PARTS = ['hat', 'neck', 'cloth'];
const RACK = PARTS.map((_, s) => [null, ...PWEAR.filter((w) => w.slot === s)]);
// 새끼에게 보이는 자리 — 모자 · 목만. 옷은 고른 채로 두고 다 자라면 보인다
export const BABY_WEAR = Object.freeze([1, 1, 0]);

// ---- 이름 — 사람 아이디와 같은 글자 규칙 · 같은 사칭 낱말, 길이만 1 ~ 8자 -----------------
export const PET_NAME_MAX = 8;
export const RESERVED = Object.freeze(['운영', '관리자', '시스템', 'admin', 'system', '개발자', 'developer']);
// 규칙에 맞으면 다듬은 이름, 아니면 빈 글(화면이 종류 이름으로 부른다)
export function petName(s) {
  if (typeof s !== 'string') return '';
  const n = s.normalize('NFC').trim();
  return /^[가-힣A-Za-z0-9_-]+$/.test(n) && n.length <= PET_NAME_MAX && !RESERVED.some((w) => n.toLowerCase().includes(w)) ? n : '';
}

// ---- 저장 — pet = { k: 지금 종류(-1 없음), out: 1 데리고 다님 · 0 숨김, hi: 1 첫 안내를 함, a: [개, 고양이] } ----------
// 하나 = { n: 이름, f: 생김새 일곱 글자, w: 입은 것 세 글자, b: 데려온 날, g: 1 다 자람, m: 마지막 밥 준 날 }. 날은 실제 날 정수이고 모르면 0
const isObj = (o) => !!o && typeof o === 'object' && !Array.isArray(o);
const nat = (n) => (Number.isSafeInteger(n) && n > 0 ? n : 0);
// 글자 하나 → 번호(글자가 없거나 B64 밖이면 0)
const digit = (c) => (c ? Math.max(0, B64.indexOf(c)) : 0);
// 앞 count 글자만 하나씩 고치고 뒤 글자는 그대로 둔다
const mend = (s, count, fix) => { const t = typeof s === 'string' ? s : ''; return Array.from({ length: count }, (_, i) => B64[fix(digit(t[i]), i)]).join('') + t.slice(count); };
// 모르는 칸까지 옮긴다. __proto__ 는 물건 뿌리를 바꾸므로 뺀다
const copy = (o) => Object.fromEntries(Object.entries(o).filter(([k]) => k !== '__proto__'));
export const newPet = () => ({ k: -1, out: 1, hi: 0, a: [null, null] });
// 지금 데리고 있는 하나 — 없거나 모르는 종류면 null
export const petOf = (pet) => (pet && (pet.k === 0 || pet.k === 1) && pet.a[pet.k]) || null;
// 데려오거나 바꾼다 — 처음 데려오는 종류는 이름이 맞아야 하고 새끼로 온다. 이미 있는 종류는 이름 · 꾸밈 · 날 그대로 다시 나온다
export function bringPet(pet, kind, name, today) {
  if (kind !== 0 && kind !== 1) return false;
  if (!pet.a[kind]) {
    const n = petName(name); if (!n) return false;
    pet.a[kind] = { n, f: B64[0].repeat(LOOKS.length), w: B64[0].repeat(PARTS.length), b: nat(today), g: 0, m: 0 }; pet.out = 1;
  }
  pet.k = kind; return true;
}
// 저장된 것을 하나씩 다시 맞춘다 — 틀린 글자 · 안 가진 옷은 그 자리만 0 이고, 모르는 것(칸 · 종류 · 번호 · 뒤 글자)은 뒤 판이 쓴 것이라 그대로 둔다.
// 데려온 날 · 밥 준 날은 앞날이어도 고치지 않는다 — 시계가 멈춘 PC 에서 한 번 열면 되돌릴 수 없다
const PNAME = ['멍이', '야옹이'];
function fixOne(q, kind, own) {
  const w = mend(q.w, PARTS.length, (v, j) => { const it = RACK[j][v]; return it && !own.includes(it.id) ? 0 : v; });
  return { ...copy(q), n: petName(q.n) || PNAME[kind], f: mend(q.f, LOOKS.length, (v) => v), w, b: nat(q.b), g: nat(q.g), m: nat(q.m) };
}
export function fixPet(s, own) {
  if (!isObj(s)) return newPet();
  const have = Array.isArray(own) ? own : [], raw = Array.isArray(s.a) ? s.a : [];
  const a = [0, 1].map((i) => (isObj(raw[i]) ? fixOne(raw[i], i, have) : null)).concat(raw.slice(2));
  return { ...copy(s), k: Number.isInteger(s.k) && s.k >= 0 && isObj(a[s.k]) ? s.k : -1, out: s.out === 0 ? 0 : 1, hi: s.hi ? 1 : 0, a };
}

// ---- 자라기 · 밥 — 오늘(today)은 실제 날 정수 ------------------------------------
// 다섯 밤이 지나면 자랄 때다. 다 자란 모습은 걸쇠 g 하나가 정하고 한 번 서면 내려가지 않는다 — 시계가 뒤로 가도 새끼로 돌아가지 않는다.
// 데려온 날을 모르면(0) 다 자란 것으로 본다
export const PET_GROW = 5;
export const isBaby = (one) => !one.g && one.b > 0;
export const canGrow = (one, today) => isBaby(one) && today - one.b >= PET_GROW;
// 때가 됐으면 걸쇠를 세운다 — 세웠으면 참
export function growPet(one, today) { if (!canGrow(one, today)) return false; one.g = 1; return true; }
// 밥은 하루에 한 번 — 마지막 밥 날이 오늘인가만 본다(앞날에 준 밥은 오늘이 아니다). 안 준 날은 아무것도 남기지 않는다
export const fedToday = (one, today) => nat(today) > 0 && one.m === today;
export function feedPet(one, today) { if (!nat(today) || fedToday(one, today)) return false; one.m = today; return true; }
// 함께한 지 며칠째 — 데려온 날이 1일째, 앞날이어도 1 아래로 안 내려간다. 데려온 날을 모르면 0(줄을 숨긴다)
export const petDays = (one, today) => (one.b > 0 ? Math.max(1, today - one.b + 1) : 0);
// 그날의 요일 글 — 자라는 날(데려온 날 + PET_GROW)과 밥 먹은 날을 이렇게 적는다
export const weekOf = (day) => '일월화수목금토'[(((day + 4) % 7) + 7) % 7] + '요일';

// ---- 이웃에게 보내는 글 -------------------------------------------------------
// pt = 열한 글자 + ':' + 이름. 첫 글자 = 종류 + 2 × 새끼, 이어 생김새 일곱 · 입은 것 셋. 데려온 날 · 밥은 싣지 않는다
const PT_MAX = 32;
// 모르는 번호는 이 판이 그릴 수 없으니 보내지도 받지도 않는다(저장에는 남는다)
const lookPart = (s) => LOOKS.map((name, i) => { const v = digit(s[i]); return B64[v < PLOOK[name].length ? v : 0]; }).join('');
const wearPart = (s) => RACK.map((list, j) => { const v = digit(s[j]); return B64[v < list.length ? v : 0]; }).join('');
// 없거나 숨겼으면 빈 글(부르는 쪽이 칸을 지운다)
export function encPet(pet) {
  const one = petOf(pet); if (!one || !pet.out) return '';
  return B64[pet.k + (isBaby(one) ? 2 : 0)] + lookPart(one.f) + wearPart(one.w) + ':' + petName(one.n);
}
// 받은 글 → { kind, baby, f, w, name }. 꼴이 아니거나(글이 아님 · 너무 김 · ':' 없음) 첫 글자가 틀리면 null, 그 밖의 틀린 · 모자란 글자는 그 칸만 0,
// 규칙 밖 이름은 빈 이름. 앞 열한 글자 뒤로 더 있으면(뒤 판이 늘린 것) 보지 않는다
export function decPet(s) {
  if (typeof s !== 'string' || s.length > PT_MAX) return null;
  const at = s.indexOf(':'), head = at > 0 ? B64.indexOf(s[0]) : -1; if (head < 0 || head > 3) return null;
  const n = 1 + LOOKS.length, code = s.slice(0, at);
  return { kind: head & 1, baby: head >> 1, f: lookPart(code.slice(1, n)), w: wearPart(code.slice(n, n + PARTS.length)), name: petName(s.slice(at + 1)) };
}
// 그림에 넘길 번호 — decPet 이 낸 것(또는 같은 꼴 { kind, baby, f, w })을 이름 붙은 번호로 편다. 새끼가 못 입는 자리는 여기서만 0 이다
export function petLook(p) {
  const out = { kind: p.kind, baby: p.baby ? 1 : 0 }, f = lookPart(p.f), w = wearPart(p.w);
  LOOKS.forEach((name, i) => { out[name] = digit(f[i]); });
  PARTS.forEach((name, j) => { out[name] = out.baby && !BABY_WEAR[j] ? 0 : digit(w[j]); });
  return out;
}
// pa = { i: 번호, o?: 남의 동물이면 그 주인 열쇠, k?: 1 밥 }. 없으면 내 동물 쓰다듬기. 밥은 주인만 주니 o 가 함께 올 수 없고,
// 모르는 칸 · 모르는 동작이 있으면 통째로 버린다(뒤 판의 동작이 하트로 잘못 보이지 않게)
const OWNER_MAX = 64;
export function encPa({ i, o, k }) { return k === 1 ? { i, k } : o ? { i, o } : { i }; }
export function decPa(v) {
  if (!isObj(v) || !Number.isSafeInteger(v.i) || Object.keys(v).some((k) => k !== 'i' && k !== 'o' && k !== 'k')) return null;
  const has = (k) => Object.hasOwn(v, k);
  if (has('k') && (v.k !== 1 || has('o'))) return null;
  if (has('o') && (typeof v.o !== 'string' || !v.o || v.o.length > OWNER_MAX)) return null;
  return encPa(v);
}

// ---- 따라가기 — 화면마다 주인 자리만 보고 같은 셈을 한다(보내는 것 0) ---------------------
// LEASH 뒤따르는 거리(px) · STILL 멈춤으로 보는 시간(초) · TURN 몸만 돌렸을 때 자리를 옮기기까지(초) · VMAX 가장 빠른 걸음(px/초) · SNAP 이보다 멀리 뛰면 새로 놓음(px)
export const LEASH = 18, STILL = 0.35, TURN = 2, VMAX = 150, SNAP = 96;
// 보는 쪽마다 곁의 차례 — 옆을 보면 뒤쪽, 위 · 아래를 보면 오른쪽 옆부터. 21 은 다 자란 동물 그림이 맨몸인 주인 그림에 안 닿는 거리고, 거기가 막혔을 때만 14 로 붙는다
const SIDE = [[[21, 0], [-21, 0], [14, 0], [-14, 0], [0, -10]], [[21, 0], [-21, 0], [14, 0], [-14, 0], [0, 9]], [[21, 1], [14, 1], [0, 9], [0, -10]], [[-21, 1], [-14, 1], [0, 9], [0, -10]]];
// 쉬는 자리 — o = { x, y: 받은(보낸) 발 점, d: 보는 쪽, stand: 자리에 앉았으면 일어설 칸 [tx, ty] }. free(x, y) 는 그 발 점이 빈 칸인가
export function restSpot(o, free) {
  if (o.stand) {
    const bx = o.stand[0] * 16 + 8, by = o.stand[1] * 16 + 11;
    for (const [dx, dy] of [[0, 0], [16, 0], [-16, 0], [0, 12]]) if (free(bx + dx, by + dy)) return [bx + dx, by + dy];
    return [Math.round(o.x) + 9, Math.round(o.y) + 1];
  }
  const x = Math.round(o.x), y = Math.round(o.y);
  // 칸 끝에 선 주인에게 21 은 두 칸 옆이다 — 사이 칸도 비어야 담 너머에 서지 않는다
  for (const [dx, dy] of SIDE[o.d]) if (free(x + dx / 2, y + dy) && free(x + dx, y + dy)) return [x + dx, y + dy];
  // 곁이 다 막혔으면 주인과 같은 칸 안에서 비켜선다(그 칸은 비어 있다)
  const cx = Math.floor(x / 16) * 16 + 8; return [x >= cx ? cx - 5 : cx + 5, y];
}
const keyOf = (t) => t.x + ',' + t.y + ',' + t.d + ',' + (t.stand || '');
// 새로 놓기 — sc: 그 사람의 장면 열쇠 · o: 그린 발 점 { x, y } · t: 받은 자리(restSpot 의 o). pts 는 주인 발자국, still 은 쉰 시간(막 온 화면에는 앉은 모습부터)
export function petNew(sc, o, t, free) {
  const [x, y] = restSpot(t, free);
  return { sc, x, y, ox: o.x, oy: o.y, pts: [], still: 3, v: 0, spot: [x, y], at: { ...t }, key: keyOf(t), want: keyOf(t), wantT: 0, via: false };
}
// 점을 차례로 이은 길이 · 그 길을 go px 만큼 나아가기(밟은 점은 목록에서 빠지고, 남은 px 를 돌려준다) · 곧은 길이 빈 칸만 지나나(1px 마다, 두 끝 점은 안 봄)
const wayLen = (p, pts) => { let len = 0, cx = p.x, cy = p.y; for (const [a, b] of pts) { len += Math.hypot(a - cx, b - cy); cx = a; cy = b; } return len; };
function tread(p, pts, go) {
  while (go > 0 && pts.length) {
    const [a, b] = pts[0], d = Math.hypot(a - p.x, b - p.y);
    if (d > go) { p.x += ((a - p.x) / d) * go; p.y += ((b - p.y) / d) * go; return 0; }
    p.x = a; p.y = b; pts.shift(); go -= d;
  }
  return go;
}
function straight(p, [a, b], free) {
  const n = Math.ceil(Math.hypot(a - p.x, b - p.y));
  for (let i = 1; i < n; i++) if (!free(p.x + ((a - p.x) * i) / n, p.y + ((b - p.y) * i) / n)) return false;
  return true;
}
// 한 걸음 — dt 초. 장면이 바뀌었거나 주인이 크게 뛰었으면 새로 놓는다(다른 장면의 같은 칸이 있어 거리만으로는 못 가른다)
export function petStep(p, sc, o, t, dt, free) {
  const mv = Math.hypot(o.x - p.ox, o.y - p.oy);
  if (p.sc !== sc || mv > SNAP) return Object.assign(p, petNew(sc, o, t, free));
  const px = p.x, py = p.y; p.ox = o.x; p.oy = o.y;
  if (t.stand) p.still = Math.max(p.still, STILL) + dt;
  else if (mv > 4 * dt) {
    p.still = 0; p.key = '';
    const l = p.pts.at(-1); if (!l || Math.hypot(o.x - l[0], o.y - l[1]) >= 2) { p.pts.push([o.x, o.y]); if (p.pts.length > 64) p.pts.shift(); }
  } else p.still += dt;
  if (p.still < STILL) {
    // 걷는 중 — 발자국을 차례로 밟아 LEASH 만큼 뒤를 따른다
    const over = Math.max(0, wayLen(p, p.pts) - LEASH);
    tread(p, p.pts, Math.min(over, VMAX * dt, over * 10 * dt + 0.2));
  } else {
    // 멈춘 첫 자리는 곧바로, 그 뒤 바뀜(도구를 쓰며 몸만 돌림)은 TURN 초 그대로일 때만 — 마지막 자리는 (자리 · 방향)만의 셈이라 어느 화면이나 같다
    const k = keyOf(t); if (k !== p.want) { p.want = k; p.wantT = 0; } else p.wantT += dt;
    if (!p.key || (p.key !== k && p.wantT >= TURN)) { p.key = k; p.via = false; p.at = { x: t.x, y: t.y, d: t.d, stand: t.stand }; }
    p.spot = restSpot(p.at, free); // 쉬는 동안 늘 다시 셈 — 막힌 칸이 생기거나 비어도(우편함 · 가구) 막 온 화면과 같은 자리
    // 막힌 칸을 질러가지 않는다 — 곧은 길이 막혔으면(모퉁이를 돌자마자 멈춤) 남은 발자국부터 밟고, 발자국이 없으면 한 번 주인 발치를 거친다.
    // 거기까지도 막혔으면(주인이 의자 뒤에서 건너 앉음) 주인처럼 바로 놓인다
    if (straight(p, p.spot, free)) p.pts.length = 0;
    else if (!p.pts.length && !p.via) {
      p.via = true; if (!straight(p, [o.x, o.y], free)) { [p.x, p.y] = p.spot; p.v = 0; return p; }
      p.pts.push([o.x, o.y]);
    }
    const len = wayLen(p, [...p.pts, p.spot]), go = Math.min(len, Math.max(20, Math.min(70, len * 6)) * dt);
    tread(p, [p.spot], tread(p, p.pts, go));
  }
  p.v = Math.hypot(p.x - px, p.y - py) / dt; return p;
}
// 자세 — 걷는 중 · 서 있음(3초까지) · 앉음 · 엎드려 잠(40초 뒤). sit 은 주인이 앉아 있나
export const petPose = (p, sit) => (p.v > 6 ? 'walk' : p.still > 40 ? 'lie' : p.still > 3 || sit ? 'sit' : 'stand');
