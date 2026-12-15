// Purpose: 텃밭마을 게임 문서 본문 — 그림 · 장면 · 농사 · 통로 · 그리기 · 화면 둘레 · 조작 · 부팅을 한 모듈에 둔다.
import { PAL, LOOK, CSS_VARS, withAlpha } from './palette.js';

// 모듈로 읽혀 엄격 모드다. 남이 보낸 글은 캔버스 fillText · textContent 로만 그린다(innerHTML 에 바깥 값을 넣지 않는다).
// ---- 바탕: 상수 · 작은 도구 -----------------------------------------------
const $ = (s, r = document) => r.querySelector(s);
// 꼴 변수(색)를 문서 뿌리에 단다 — 꼴 파일에는 색 글자가 없다
for (const [k, v] of Object.entries(CSS_VARS)) document.documentElement.style.setProperty('--' + k, v);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32((Date.now() ^ (Math.random() * 1e9)) | 0);
const ri = (n) => Math.floor(rand() * n);
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
// 글꼴은 바깥에서 받지 않는다 — 앱 글꼴 줄과 같은 시스템 글꼴
const FONT = "'Noto Sans KR', 'Malgun Gothic', 'Apple SD Gothic Neo', system-ui, sans-serif";
// 남이 보낸 글은 글로만 쓴다 — 허브와 같은 규칙: 제어 문자(Cc) · < · > 만 걷고 코드 포인트 max 개로 자른다.
// 이모지 결합(ZWJ) · 변형 선택자는 남긴다(합친 이모지가 깨지지 않게).
function cleanText(s, max) {
  if (typeof s !== 'string') return '';
  return Array.from(s.replace(/[\p{Cc}<>]/gu, '')).slice(0, max).join('');
}
function hexRGB(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
function shade(col, f) {
  const k = (v) => clamp(Math.round(f > 0 ? v + (255 - v) * f : v * (1 + f)), 0, 255);
  return '#' + hexRGB(col).map((v) => k(v).toString(16).padStart(2, '0')).join('');
}

// 모습 팔레트 — 모습 글자(5자리)는 피부 · 머리 모양 · 머리 색 · 윗옷 · 바지 번호다.
const SKIN = LOOK.skin;
const HAIRS = ['짧은 머리', '긴 머리', '올림 머리', '모자'];
const HAIRC = LOOK.hair;
const SHIRT = LOOK.shirt;
const PANTS = LOOK.pants;
const LOOK_MAX = [SKIN.length, HAIRS.length, HAIRC.length, SHIRT.length, PANTS.length];
function validLook(s) {
  if (typeof s !== 'string' || !/^[0-9]{5}$/.test(s)) return false;
  for (let i = 0; i < 5; i++) if (+s[i] >= LOOK_MAX[i]) return false;
  return true;
}
function randomLook() { return LOOK_MAX.map((m) => ri(m)).join(''); }
const lookShirt = (lk) => SHIRT[+lk[3]] || SHIRT[0];

// 하루 · 날씨 — 모든 사람이 같은 시계를 본다(하루 = 실제 5분, 06:00 ~ 02:00).
const DAY_MS = 5 * 60 * 1000;
const EPOCH = Date.UTC(2026, 0, 1);
const dayNow = () => Math.floor((Date.now() - EPOCH) / DAY_MS);
const dayFrac = () => ((Date.now() - EPOCH) % DAY_MS) / DAY_MS;
const gameHour = () => 6 + dayFrac() * 20;
function clockText() {
  const h = gameHour(); const hh = Math.floor(h) % 24; const mm = Math.floor((h % 1) * 6) * 10;
  return String(hh).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
}
function weatherOf(day) { const r = mulberry32(day * 9973 + 17)(); return r < 0.25 ? 'rain' : r < 0.5 ? 'cloud' : 'sun'; }
const WEATHER_KO = { sun: '맑음', cloud: '흐림', rain: '비' };
function darknessAt(h) {
  if (h < 17) return 0;
  if (h < 19) return ((h - 17) / 2) * 0.35;
  if (h < 21) return 0.35 + ((h - 19) / 2) * 0.4;
  return 0.75;
}
const dayLabel = (d) => (((d % 28) + 28) % 28) + 1;

// ---- 그림: 이미지 파일 없이 코드로 그린 도트 그림 ------------------------------
function mk(w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d'); x.imageSmoothingEnabled = false; return [c, x];
}
function R(x, X, Y, W, H, col) { x.fillStyle = col; x.fillRect(X, Y, W, H); }
function ell(x, cx, cy, rx, ry, col) {
  x.fillStyle = col;
  for (let dy = -ry; dy <= ry; dy++) {
    const h = Math.floor(rx * Math.sqrt(Math.max(0, 1 - (dy * dy) / (ry * ry || 1))) + 0.35);
    x.fillRect(cx - h, cy + dy, h * 2 + 1, 1);
  }
}
// 불투명한 칸 둘레에 1px 테두리를 둘러 도트 그림 맛을 낸다.
function outline(c, col = PAL.outline) {
  const x = c.getContext('2d'); const w = c.width, h = c.height;
  const d = x.getImageData(0, 0, w, h); const a = d.data; const o = new Uint8ClampedArray(a);
  const [r, g, b] = hexRGB(col);
  for (let y = 0; y < h; y++) for (let X = 0; X < w; X++) {
    const i = (y * w + X) * 4; if (a[i + 3] > 0) continue;
    if ((X > 0 && a[i - 1] > 0) || (X < w - 1 && a[i + 7] > 0) || (y > 0 && a[i - w * 4 + 3] > 0) || (y < h - 1 && a[i + w * 4 + 3] > 0)) {
      o[i] = r; o[i + 1] = g; o[i + 2] = b; o[i + 3] = 255;
    }
  }
  x.putImageData(new ImageData(o, w, h), 0, 0); return c;
}
function mirror(c) { const [m, x] = mk(c.width, c.height); x.translate(c.width, 0); x.scale(-1, 1); x.drawImage(c, 0, 0); return m; }
// 바깥 1px 여백을 둔 그리기 손잡이(테두리 자리)
function pen(x) {
  return {
    P: (X, Y, W, H, col) => R(x, X + 1, Y + 1, W, H, col),
    E: (cx, cy, rx, ry, col) => ell(x, cx + 1, cy + 1, rx, ry, col),
  };
}
const ART = { ch: new Map(), crop: [], fence: new Map(), furn: new Map(), mail: new Map(), icon: {}, emo: {}, ground: new Map() };

// ---- 땅 칸 ----------------------------------------------------------------
const G = { GRASS: 0, PATH: 1, STONE: 2, WATER: 3, FIELD: 4, FLOOR: 5, WALL: 6, SIDE: 7, VOID: 8, MAT: 9 };
const GRASS = [PAL.grass, PAL.grassDark, PAL.grassLight];
const r16 = (r) => (r() * 16) | 0;
function pGrass(x, px, py, r, field) {
  R(x, px, py, 16, 16, field ? PAL.field : GRASS[0]);
  for (let i = 0; i < 7; i++) R(x, px + r16(r), py + r16(r), 1, 1, GRASS[1]);
  for (let i = 0; i < 4; i++) R(x, px + r16(r), py + r16(r), 1, 1, GRASS[2]);
  if (field) for (let i = 0; i < 3; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.brown42);
  if (r() < 0.35) {
    const tx = px + 2 + ((r() * 11) | 0), ty = py + 4 + ((r() * 9) | 0);
    R(x, tx, ty, 1, 2, GRASS[1]); R(x, tx + 1, ty - 1, 1, 3, GRASS[2]); R(x, tx + 2, ty + 1, 1, 1, GRASS[1]);
  }
}
function pFlowers(x, px, py, r) {
  const cols = [PAL.cream18, PAL.yellow05, PAL.pink05, PAL.blue22];
  const n = 1 + ((r() * 3) | 0);
  for (let i = 0; i < n; i++) {
    const fx = px + 3 + ((r() * 10) | 0), fy = py + 3 + ((r() * 9) | 0), c = cols[(r() * 4) | 0];
    R(x, fx, fy + 1, 1, 3, PAL.green04); R(x, fx - 1, fy, 3, 1, c); R(x, fx, fy - 1, 1, 3, c); R(x, fx, fy, 1, 1, PAL.yellow04);
  }
}
function pPath(x, px, py, r, nb) {
  R(x, px, py, 16, 16, PAL.tan17);
  for (let i = 0; i < 6; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.tan08);
  for (let i = 0; i < 3; i++) R(x, px + r16(r), py + r16(r), 2, 1, PAL.tan26);
  if (r() < 0.4) { const a = px + 3 + ((r() * 9) | 0), b = py + 3 + ((r() * 9) | 0); R(x, a, b, 2, 2, PAL.tan13); R(x, a, b, 1, 1, PAL.tan30); }
  const soft = (t) => t === G.PATH || t === G.STONE || t === G.VOID;
  const jag = (vertical, X, Y) => { for (let i = 0; i < 16; i += 3) { if (vertical) R(x, X, Y + i, 1, 1, GRASS[0]); else R(x, X + i, Y, 1, 1, GRASS[0]); } };
  if (!soft(nb(0, -1))) { R(x, px, py, 16, 2, GRASS[0]); jag(false, px + 1, py + 2); }
  if (!soft(nb(0, 1))) { R(x, px, py + 14, 16, 2, GRASS[0]); jag(false, px, py + 13); }
  if (!soft(nb(-1, 0))) { R(x, px, py, 2, 16, GRASS[0]); jag(true, px + 2, py + 1); }
  if (!soft(nb(1, 0))) { R(x, px + 14, py, 2, 16, GRASS[0]); jag(true, px + 13, py); }
}
function pStone(x, px, py, r, nb) {
  R(x, px, py, 16, 16, PAL.tan28);
  const gr = PAL.tan14;
  R(x, px, py + 7, 16, 1, gr); R(x, px, py + 15, 16, 1, gr);
  R(x, px + 7, py, 1, 7, gr); R(x, px + 3, py + 8, 1, 7, gr); R(x, px + 11, py + 8, 1, 7, gr);
  for (let i = 0; i < 4; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.cream07);
  for (let i = 0; i < 2; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.tan19);
  const st = (t) => t === G.STONE;
  if (!st(nb(0, -1))) R(x, px, py, 16, 1, PAL.tan03);
  if (!st(nb(0, 1))) R(x, px, py + 15, 16, 1, PAL.gray05);
  if (!st(nb(-1, 0))) R(x, px, py, 1, 16, PAL.tan03);
  if (!st(nb(1, 0))) R(x, px + 15, py, 1, 16, PAL.gray05);
}
function pWater(x, px, py, r, nb, f) {
  R(x, px, py, 16, 16, PAL.blue09); R(x, px, py + 9, 16, 7, PAL.blue07);
  const s = (r() * 16) | 0;
  for (let k = 0; k < 2; k++) {
    const lx = (s + k * 7 + f * 3) % 13, ly = ((s * 3 + k * 6) % 12) + 2;
    R(x, px + lx, py + ly, 3, 1, PAL.blue21);
  }
  const land = (t) => t !== G.WATER;
  if (land(nb(0, -1))) { R(x, px, py, 16, 2, PAL.tan27); R(x, px, py + 2, 16, 1, PAL.blue26); }
  if (land(nb(0, 1))) { R(x, px, py + 14, 16, 2, PAL.tan27); R(x, px, py + 13, 16, 1, PAL.blue26); }
  if (land(nb(-1, 0))) { R(x, px, py, 2, 16, PAL.tan27); R(x, px + 2, py, 1, 16, PAL.blue26); }
  if (land(nb(1, 0))) { R(x, px + 14, py, 2, 16, PAL.tan27); R(x, px + 13, py, 1, 16, PAL.blue26); }
}
const FLOORS = [{ n: '밝은 나무', c: PAL.tan07 }, { n: '체크 타일', c: PAL.cream05 }, { n: '짙은 나무', c: PAL.brown22 }, { n: '분홍 카펫', c: PAL.pink03 }];
const WALLS = [{ n: '크림 꽃무늬', c: PAL.cream06 }, { n: '민트 줄무늬', c: PAL.green23 }, { n: '나무 판자', c: PAL.wood }, { n: '하늘 물방울', c: PAL.blue23 }];
function pFloor(x, px, py, tx, ty, st) {
  if (st === 0 || st === 2) {
    const base = st ? PAL.brown22 : PAL.tan07, ln = st ? PAL.brown09 : PAL.brown37, hi = st ? PAL.brown29 : PAL.tan15;
    R(x, px, py, 16, 16, base);
    for (let k = 0; k < 4; k++) { R(x, px, py + k * 4 + 3, 16, 1, ln); R(x, px, py + k * 4, 16, 1, hi); }
    const off = (ty * 5 + tx * 7) % 16;
    for (let k = 0; k < 4; k++) R(x, px + ((off + k * 9) % 16), py + k * 4, 1, 3, ln);
  } else if (st === 1) {
    R(x, px, py, 16, 16, PAL.cream08); R(x, px, py, 8, 8, PAL.tan24); R(x, px + 8, py + 8, 8, 8, PAL.tan24);
    R(x, px + 1, py + 1, 2, 1, PAL.cream15);
  } else {
    R(x, px, py, 16, 16, PAL.pink03);
    for (let yy = 1; yy < 16; yy += 4) for (let xx = ((yy >> 2) & 1) * 2 + 1; xx < 16; xx += 4) R(x, px + xx, py + yy, 1, 1, PAL.pink09);
  }
}
function pWall(x, px, py, tx, ty, st) {
  const W = WALLS[st].c;
  R(x, px, py, 16, 16, W);
  if (st === 0) { for (let yy = 4; yy < 16; yy += 6) for (let xx = ((yy / 6) & 1) * 4 + 2; xx < 16; xx += 8) { R(x, px + xx, py + yy, 1, 1, PAL.red11); R(x, px + xx - 1, py + yy + 1, 1, 1, PAL.green20); } }
  else if (st === 1) { for (let xx = 0; xx < 16; xx += 8) R(x, px + xx, py, 4, 16, PAL.green22); }
  else if (st === 2) { for (let xx = 4; xx < 16; xx += 5) R(x, px + xx, py, 1, 16, PAL.brown25); R(x, px, py, 16, 1, PAL.tan06); }
  else { for (let yy = 3; yy < 16; yy += 6) for (let xx = ((yy / 6) & 1) * 4 + 2; xx < 16; xx += 8) R(x, px + xx, py + yy, 2, 2, PAL.blue29); }
  if (ty === 0) { R(x, px, py, 16, 3, PAL.brown13); R(x, px, py + 3, 16, 1, PAL.brown30); }
  if (ty === 1) { R(x, px, py + 12, 16, 3, PAL.brown13); R(x, px, py + 12, 16, 1, PAL.brown30); R(x, px, py + 15, 16, 1, PAL.brown04); }
}

// ---- 사람 --------------------------------------------------------------
function charCanvas(lk, dir, fr) {
  const [c, x] = mk(18, 29); const { P } = pen(x);
  const sk = SKIN[+lk[0]], hs = +lk[1], hc = HAIRC[+lk[2]], sh = SHIRT[+lk[3]], pa = PANTS[+lk[4]];
  const skD = shade(sk, -0.14), shD = shade(sh, -0.24), paD = shade(pa, -0.28), hcL = shade(hc, 0.28), hcD = shade(hc, -0.14), shoe = PAL.brown02;
  const capC = shade(sh, -0.35), capL = shade(capC, 0.35);
  const side = dir >= 2, up = dir === 1;
  if (hs === 1) { if (!side) P(2, 4, 12, 11, hcD); else P(8, 4, 5, 11, hcD); }
  // 다리
  if (!side) {
    const l = fr === 1 ? -1 : 0, rr = fr === 2 ? -1 : 0;
    P(5, 19 + l, 3, 5, pa); P(5, 24 + l, 3, 2, shoe); P(8, 19 + rr, 3, 5, paD); P(8, 24 + rr, 3, 2, shoe);
  } else if (fr === 0) { P(6, 19, 4, 5, pa); P(5, 24, 5, 2, shoe); }
  else { const a = fr === 1 ? 4 : 8, b = fr === 1 ? 8 : 4; P(b, 19, 3, 5, paD); P(b, 24, 3, 2, shoe); P(a, 19, 3, 5, pa); P(a - 1, 24, 4, 2, shoe); }
  // 몸 · 팔
  if (!side) {
    P(4, 12, 8, 7, sh); P(11, 12, 1, 7, shD); P(4, 18, 8, 1, shD); if (!up) P(7, 12, 2, 1, shade(sh, 0.35));
    const a = fr === 1 ? 1 : fr === 2 ? -1 : 0;
    P(2, 12 - a, 2, 3, sh); P(2, 15 - a, 2, 2, sk); P(12, 12 + a, 2, 3, shD); P(12, 15 + a, 2, 2, skD);
  } else {
    P(5, 12, 6, 7, sh); P(10, 12, 1, 7, shD); P(5, 18, 6, 1, shD);
    const ax = fr === 1 ? 5 : fr === 2 ? 9 : 7; P(ax, 13, 2, 3, shD); P(ax, 16, 2, 2, sk);
  }
  // 얼굴
  P(4, 2, 8, 10, sk); if (!side) { P(3, 3, 1, 8, sk); P(12, 3, 1, 8, skD); } else P(3, 4, 1, 6, sk);
  P(4, 11, 8, 1, skD);
  if (dir === 0) { P(5, 7, 1, 2, PAL.outline); P(10, 7, 1, 2, PAL.outline); P(4, 9, 2, 1, PAL.red14); P(10, 9, 2, 1, PAL.red14); }
  if (side) { P(5, 7, 1, 2, PAL.outline); P(5, 9, 2, 1, PAL.red14); }
  // 머리카락 · 모자
  if (hs === 3) {
    if (dir === 0) { P(3, 1, 10, 3, capC); P(2, 4, 12, 1, capC); P(3, 5, 1, 2, hc); P(12, 5, 1, 2, hc); P(5, 1, 3, 1, capL); }
    else if (up) { P(3, 1, 10, 4, capC); P(3, 5, 10, 5, hc); P(5, 1, 3, 1, capL); }
    else { P(4, 1, 8, 3, capC); P(1, 4, 6, 1, capC); P(9, 4, 3, 4, hc); P(5, 1, 3, 1, capL); }
  } else {
    if (dir === 0) {
      P(3, 1, 10, 3, hc); P(3, 4, 1, hs === 1 ? 8 : 3, hc); P(12, 4, 1, hs === 1 ? 8 : 3, hc); P(4, 4, 4, 1, hc); P(5, 1, 4, 1, hcL);
    } else if (up) {
      P(3, 1, 10, hs === 1 ? 13 : 10, hc); P(4, hs === 1 ? 14 : 11, 8, 1, hcD); P(5, 2, 3, 1, hcL);
    } else {
      P(4, 1, 8, 3, hc); P(9, 4, hs === 1 ? 4 : 3, hs === 1 ? 10 : 5, hc); P(4, 4, 2, 1, hc); P(5, 1, 3, 1, hcL);
    }
    if (hs === 2) { if (side) { P(10, -1, 3, 3, hc); P(11, -1, 1, 1, hcL); } else { P(6, -1, 4, 2, hc); P(7, -1, 2, 1, hcL); } }
  }
  return outline(c);
}
function charSprite(lk, dir, fr) {
  const key = lk + dir + fr; let s = ART.ch.get(key);
  if (!s) { s = dir === 3 ? mirror(charSprite(lk, 2, fr)) : charCanvas(lk, dir, fr); if (ART.ch.size > 800) ART.ch.delete(ART.ch.keys().next().value); ART.ch.set(key, s); } // 모습을 자꾸 바꾸는 이웃이 있어도 그림 칸은 800개까지만
  return s;
}

// ---- 작물 ----------------------------------------------------------------
function cropCanvas(ci, s) {
  const [c, x] = mk(18, 34); const { P, E } = pen(x);
  const LG = PAL.green11, LD = PAL.green02, LL = PAL.green18, ST = PAL.green06, b = 29;
  if (s === 0) { P(5, b - 1, 6, 2, PAL.brown14); P(6, b - 2, 4, 1, PAL.brown23); P(6, b - 2, 1, 1, PAL.yellow10); P(9, b - 1, 1, 1, PAL.yellow10); return outline(c); }
  if (s === 1) { P(7, b - 4, 2, 4, ST); E(5, b - 5, 2, 1, LG); E(10, b - 6, 2, 1, LL); return outline(c); }
  if (ci === 0) {
    if (s === 2) { P(7, b - 6, 2, 6, ST); E(5, b - 6, 3, 2, LG); E(11, b - 7, 3, 2, LG); E(8, b - 9, 2, 3, LL); }
    else { E(8, b - 1, 4, 3, PAL.cream16); P(5, b - 4, 7, 1, PAL.pink04); P(6, b - 2, 2, 1, PAL.white); E(4, b - 8, 3, 3, LG); E(12, b - 9, 3, 3, LG); E(8, b - 12, 3, 4, LL); P(8, b - 12, 1, 7, LD); }
  } else if (ci === 1) {
    E(8, b - 3, s >= 3 ? 6 : 4, s >= 3 ? 4 : 3, LG); E(7, b - 5, s >= 3 ? 4 : 3, 2, LL); P(5, b - 2, 6, 1, LD);
    if (s === 3) [[4, b - 5], [11, b - 4], [8, b - 7]].forEach(([a, y]) => { P(a - 1, y, 3, 1, PAL.bubble); P(a, y - 1, 1, 3, PAL.bubble); P(a, y, 1, 1, PAL.yellow05); });
    if (s >= 4) [[4, b - 4], [11, b - 3], [8, b - 6], [13, b - 6]].forEach(([a, y]) => { P(a - 1, y, 3, 3, PAL.red07); P(a - 1, y, 1, 1, PAL.red13); P(a, y + 1, 1, 1, PAL.yellow05); P(a, y - 1, 1, 1, LD); });
  } else {
    const h = [0, 0, 7, 13, 19, 21][s];
    P(7, b - h, 2, h, ST); P(8, b - h, 1, h, LD);
    E(4, b - Math.floor(h * 0.35) - 1, 3, 2, LG); E(12, b - Math.floor(h * 0.55) - 1, 3, 2, LG);
    if (s >= 4) E(4, b - Math.floor(h * 0.75), 3, 2, LL);
    if (s === 4) { E(8, b - h - 1, 3, 3, PAL.green13); P(7, b - h - 2, 2, 1, LL); }
    if (s === 5) { E(8, b - h - 2, 6, 6, PAL.gold); E(8, b - h - 2, 5, 5, PAL.yellow02); E(8, b - h - 2, 3, 3, PAL.brown10); P(7, b - h - 3, 1, 1, PAL.slotEdge); P(9, b - h - 1, 1, 1, PAL.slotEdge); P(3, b - h - 4, 1, 1, PAL.yellow08); }
  }
  return outline(c);
}

// ---- 놓을 것 ---------------------------------------------------------------
function treeCanvas(v) {
  const [c, x] = mk(34, 46); const { P, E } = pen(x);
  P(13, 30, 6, 12, PAL.post); P(17, 30, 2, 12, PAL.brown07); P(11, 40, 10, 2, PAL.brown07);
  E(16, 19, 15, 13, PAL.green01); E(15, 17, 13, 11, PAL.green07); E(12, 13, 7, 6, PAL.green12); E(10, 10, 3, 2, PAL.green17);
  E(22, 22, 5, 3, PAL.green05);
  if (v === 1) [[7, 20], [20, 12], [24, 21], [13, 25], [17, 18]].forEach(([a, b]) => { P(a, b, 2, 2, PAL.red08); P(a, b, 1, 1, PAL.red12); });
  if (v === 2) [[7, 18], [20, 11], [25, 20], [12, 24], [16, 15], [22, 26]].forEach(([a, b]) => { P(a, b, 2, 2, PAL.pink08); P(a, b, 1, 1, PAL.white); });
  return outline(c);
}
function bushCanvas() { const [c, x] = mk(22, 18); const { P, E } = pen(x); E(10, 10, 9, 6, PAL.green05); E(9, 8, 7, 5, PAL.green10); E(6, 6, 3, 2, PAL.green15); P(12, 7, 2, 2, PAL.violet02); P(5, 11, 2, 2, PAL.violet02); return outline(c); }
function rockCanvas() { const [c, x] = mk(18, 14); const { P, E } = pen(x); E(8, 7, 7, 5, PAL.gray06); E(7, 6, 6, 4, PAL.gray09); P(4, 4, 3, 1, PAL.gray10); P(10, 9, 3, 1, PAL.gray04); return outline(c); }
function lampCanvas() { const [c, x] = mk(12, 34); const { P } = pen(x); P(4, 10, 2, 20, PAL.gray02); P(2, 29, 6, 3, PAL.gray01); P(0, 1, 10, 2, PAL.gray01); P(1, 3, 8, 7, PAL.gray01); P(2, 4, 6, 5, PAL.yellow11); P(3, 5, 2, 2, PAL.cream17); return outline(c); }
function fountainCanvas() {
  const [c, x] = mk(66, 52); const { P, E } = pen(x);
  E(32, 34, 31, 15, PAL.gray08); E(32, 33, 29, 13, PAL.tan25); E(32, 33, 26, 10, PAL.blue10); E(32, 35, 22, 7, PAL.blue07);
  P(29, 12, 6, 22, PAL.tan20); P(33, 12, 2, 22, PAL.gray08); E(32, 12, 10, 4, PAL.tan25); E(32, 11, 8, 2, PAL.blue13);
  P(31, 4, 2, 7, PAL.tan20); P(10, 30, 6, 1, PAL.blue21); P(44, 37, 7, 1, PAL.blue21);
  return outline(c);
}
function shopCanvas() {
  const [c, x] = mk(66, 60); const { P } = pen(x);
  P(2, 16, 4, 40, PAL.post); P(58, 16, 4, 40, PAL.post);
  P(0, 34, 64, 22, PAL.wood); P(0, 34, 64, 3, PAL.woodLight); P(0, 52, 64, 4, PAL.woodDeep);
  for (let i = 0; i < 4; i++) { const bx = 6 + i * 14; P(bx, 26, 11, 9, [PAL.yellow06, PAL.orange05, PAL.green21, PAL.blue20][i]); P(bx, 26, 11, 2, PAL.blackA13); P(bx + 3, 29, 5, 4, PAL.whiteA53); }
  for (let i = 0; i < 8; i++) P(i * 8, 4, 8, 13, i % 2 ? PAL.cream14 : PAL.red06);
  for (let i = 0; i < 8; i++) P(i * 8 + 1, 17, 6, 2, i % 2 ? PAL.cream14 : PAL.red06);
  P(0, 2, 64, 3, PAL.red02); P(24, 40, 16, 8, PAL.cream14); P(26, 42, 12, 1, PAL.woodDeep); P(26, 45, 9, 1, PAL.woodDeep);
  return outline(c);
}
function boardCanvas() {
  const [c, x] = mk(34, 36); const { P } = pen(x);
  P(4, 14, 3, 20, PAL.post); P(25, 14, 3, 20, PAL.post); P(0, 0, 32, 22, PAL.brown36); P(2, 2, 28, 18, PAL.tan10);
  P(4, 4, 9, 7, PAL.cream19); P(15, 5, 12, 6, PAL.cream11); P(6, 13, 10, 5, PAL.blue27); P(19, 13, 8, 5, PAL.cream19);
  P(8, 4, 1, 1, PAL.tomato); P(20, 5, 1, 1, PAL.teal02); P(10, 13, 1, 1, PAL.yellow06);
  P(0, 0, 32, 2, PAL.post);
  return outline(c);
}
function mailCanvas(col) {
  const [c, x] = mk(16, 28); const { P } = pen(x);
  P(6, 12, 3, 14, PAL.post); P(1, 4, 13, 9, col); P(2, 3, 11, 1, col); P(1, 4, 13, 1, shade(col, 0.3)); P(1, 11, 13, 2, shade(col, -0.25));
  P(4, 7, 7, 1, PAL.outline); P(13, 1, 1, 7, PAL.red05); P(13, 1, 3, 3, PAL.red10);
  return outline(c);
}
function benchCanvas() { const [c, x] = mk(34, 22); const { P } = pen(x); P(0, 2, 32, 5, PAL.wood); P(0, 9, 32, 4, PAL.tan05); P(0, 13, 32, 1, PAL.woodDeep); P(2, 13, 3, 6, PAL.brown07); P(27, 13, 3, 6, PAL.brown07); P(2, 6, 2, 4, PAL.brown07); P(28, 6, 2, 4, PAL.brown07); return outline(c); }
function binCanvas() { const [c, x] = mk(26, 22); const { P } = pen(x); P(0, 6, 24, 14, PAL.brown32); P(0, 6, 24, 2, PAL.tan05); P(0, 2, 24, 5, PAL.brown21); P(0, 2, 24, 1, PAL.brown36); P(5, 6, 2, 14, PAL.brown21); P(17, 6, 2, 14, PAL.brown21); P(9, 11, 6, 4, PAL.gold); P(10, 12, 4, 2, PAL.yellow01); return outline(c); }
function houseCanvas() {
  const [c, x] = mk(98, 90); const { P } = pen(x);
  P(70, 2, 9, 16, PAL.brown36); P(68, 0, 13, 3, PAL.brown19);
  for (let y = 0; y < 36; y++) { const inset = Math.max(0, Math.round(15 - y * 0.45)); P(inset, 4 + y, 96 - inset * 2, 1, y % 6 === 5 ? PAL.red03 : (y % 6 === 0 ? PAL.red09 : PAL.red04)); }
  for (let y = 4; y < 40; y += 6) for (let xx = (y / 6) % 2 ? 4 : 10; xx < 92; xx += 12) P(xx, y + 1, 1, 4, PAL.red03);
  P(0, 39, 96, 2, PAL.red01);
  P(4, 41, 88, 40, PAL.cream02); for (let y = 46; y < 80; y += 6) P(4, y, 88, 1, PAL.tan22);
  P(4, 41, 3, 40, PAL.woodDeep); P(89, 41, 3, 40, PAL.woodDeep); P(4, 77, 88, 4, PAL.tan04); P(4, 77, 88, 1, PAL.tan16);
  const win = (wx) => { P(wx, 50, 18, 16, PAL.woodDeep); P(wx + 2, 52, 14, 12, PAL.blue19); P(wx + 8, 52, 2, 12, PAL.woodDeep); P(wx + 2, 57, 14, 2, PAL.woodDeep); P(wx + 3, 53, 3, 2, PAL.blue30); P(wx - 1, 66, 20, 3, PAL.brown16); };
  win(10); win(62);
  [[62, 66], [66, 65], [71, 66], [75, 65], [79, 66]].forEach(([a, b], i) => P(a, b - 2, 3, 3, [PAL.pink05, PAL.yellow05, PAL.tomato, PAL.blue22, PAL.pink05][i]));
  P(34, 54, 12, 27, PAL.brown16); P(35, 55, 4, 10, PAL.brown11); P(41, 55, 4, 10, PAL.brown11); P(35, 68, 4, 10, PAL.brown11); P(41, 68, 4, 10, PAL.brown11); P(43, 66, 2, 2, PAL.gold);
  P(31, 81, 18, 3, PAL.tan16);
  return outline(c);
}
function fenceCanvas(m) {
  const [c, x] = mk(18, 20); const { P } = pen(x); const W = PAL.tan10, D = PAL.brown35, L = PAL.tan21;
  if (m & 1) { P(0, 6, 7, 2, W); P(0, 11, 7, 2, W); }
  if (m & 2) { P(9, 6, 7, 2, W); P(9, 11, 7, 2, W); }
  if (m & 4) P(7, -1, 2, 4, D);
  if (m & 8) P(7, 15, 2, 3, D);
  P(6, 3, 4, 13, W); P(9, 3, 1, 13, D); P(6, 2, 4, 1, L);
  return outline(c);
}
const fenceSprite = (m) => { let s = ART.fence.get(m); if (!s) { s = fenceCanvas(m); ART.fence.set(m, s); } return s; };
const mailSprite = (col) => { let s = ART.mail.get(col); if (!s) { s = mailCanvas(col); ART.mail.set(col, s); } return s; };
function soilCanvas(w) {
  const [c, x] = mk(16, 16); const b = w ? PAL.brown08 : PAL.brown26, l = w ? PAL.brown03 : PAL.brown15, h = w ? PAL.brown18 : PAL.brown38;
  R(x, 1, 1, 14, 14, b); R(x, 1, 1, 14, 1, h); for (let k = 4; k < 15; k += 4) R(x, 1, k, 14, 1, l);
  R(x, 0, 2, 1, 12, l); R(x, 15, 2, 1, 12, l); R(x, 2, 0, 12, 1, l); R(x, 2, 15, 12, 1, l);
  if (w) { R(x, 4, 6, 2, 1, PAL.brown34); R(x, 10, 10, 2, 1, PAL.brown34); R(x, 7, 2, 1, 1, PAL.brown34); }
  return c;
}

// ---- 가구 -------------------------------------------------------------------
// w · h 는 바닥 칸 수, up 은 칸 위로 솟는 높이(px), layer 는 solid(부딪힘) · floor(밟고 다님) · wall(벽에 걺)
const FURN = [
  { id: 'bed', n: '침대', w: 2, h: 2, up: 6, price: 120, layer: 'solid' },
  { id: 'table', n: '탁자', w: 2, h: 1, up: 6, price: 60, layer: 'solid' },
  { id: 'chair', n: '의자', w: 1, h: 1, up: 8, price: 25, layer: 'solid' },
  { id: 'plant', n: '화분', w: 1, h: 1, up: 12, price: 30, layer: 'solid' },
  { id: 'shelf', n: '책장', w: 2, h: 1, up: 18, price: 80, layer: 'solid' },
  { id: 'rug', n: '러그', w: 3, h: 2, up: 0, price: 50, layer: 'floor' },
  { id: 'lamp', n: '스탠드', w: 1, h: 1, up: 14, price: 40, layer: 'solid', light: 1 },
  { id: 'sofa', n: '소파', w: 2, h: 1, up: 9, price: 100, layer: 'solid' },
  { id: 'frame', n: '그림 액자', w: 1, h: 1, up: 0, price: 35, layer: 'wall' },
  { id: 'teddy', n: '곰 인형', w: 1, h: 1, up: 4, price: 20, layer: 'solid' },
  { id: 'bowl', n: '어항', w: 1, h: 1, up: 10, price: 70, layer: 'solid' },
  { id: 'clock', n: '벽시계', w: 1, h: 1, up: 0, price: 45, layer: 'wall' },
];
const FURN_BY = Object.fromEntries(FURN.map((f, i) => [f.id, Object.assign(f, { i })]));
function furnCanvas(f) {
  const W = f.w * 16, H = f.h * 16 + f.up; const [c, x] = mk(W + 2, H + 2); const { P, E } = pen(x);
  switch (f.id) {
    case 'bed': P(0, 0, 32, 9, PAL.woodDeep); P(2, 2, 28, 2, PAL.brown41); P(1, 7, 30, 30, PAL.cream12); P(5, 9, 22, 7, PAL.white); P(5, 15, 22, 1, PAL.cream01); P(1, 18, 30, 17, PAL.blue12); P(1, 18, 30, 2, PAL.blue18); for (let i = 4; i < 30; i += 8) P(i, 24, 3, 3, PAL.blue08); P(0, 34, 32, 4, PAL.woodDeep); break;
    case 'table': P(0, 4, 32, 9, PAL.wood); P(0, 4, 32, 2, PAL.tan12); P(0, 12, 32, 2, PAL.woodDeep); P(2, 14, 3, 8, PAL.brown20); P(27, 14, 3, 8, PAL.brown20); P(13, 0, 5, 5, PAL.cream13); P(14, 1, 3, 1, PAL.blue20); P(21, 2, 3, 3, PAL.tomato); break;
    case 'chair': P(3, 0, 10, 10, PAL.brown36); P(5, 2, 6, 6, PAL.wood); P(2, 10, 12, 5, PAL.wood); P(2, 10, 12, 1, PAL.tan12); P(3, 15, 2, 8, PAL.brown20); P(11, 15, 2, 8, PAL.brown20); break;
    case 'plant': E(8, 7, 6, 5, PAL.green07); E(5, 4, 3, 3, PAL.green12); E(11, 3, 3, 4, PAL.green11); P(7, 1, 2, 3, PAL.green17); P(3, 16, 10, 9, PAL.orange02); P(2, 15, 12, 3, PAL.orange03); P(4, 22, 8, 3, PAL.brown31); break;
    case 'shelf': P(0, 0, 32, 33, PAL.brown20); P(2, 2, 28, 29, PAL.brown06); for (let r = 0; r < 3; r++) { const y = 2 + r * 10; P(2, y + 8, 28, 2, PAL.woodDeep); let bx = 3; [PAL.tomato, PAL.blue06, PAL.yellow06, PAL.teal02, PAL.pink06, PAL.violet01, PAL.green24].forEach((col, i) => { const bw = 2 + ((i + r) % 3); if (bx + bw < 29) P(bx, y + 1 + ((i * 3 + r) % 3), bw, 7 - ((i * 3 + r) % 3), col); bx += bw + 1; }); } break;
    case 'rug': P(0, 0, 48, 32, PAL.orange01); P(2, 2, 44, 28, PAL.yellow06); P(4, 4, 40, 24, PAL.orange01); for (let i = 8; i < 44; i += 8) { P(i, 14, 4, 4, PAL.cream14); P(i + 1, 12, 2, 8, PAL.cream14); } P(-1, 2, 1, 28, PAL.cream14); P(48, 2, 1, 28, PAL.cream14); break;
    case 'lamp': P(2, 0, 12, 8, PAL.yellow09); P(3, 1, 10, 2, PAL.cream10); P(2, 7, 12, 2, PAL.tan11); P(7, 9, 2, 12, PAL.brown13); P(4, 21, 8, 4, PAL.brown13); break;
    case 'sofa': P(0, 0, 32, 11, PAL.green09); P(2, 2, 28, 3, PAL.green14); P(0, 9, 32, 10, PAL.green14); P(0, 9, 32, 2, PAL.green19); P(0, 6, 5, 15, PAL.green03); P(27, 6, 5, 15, PAL.green03); P(15, 10, 1, 8, PAL.green03); P(2, 21, 3, 3, PAL.brown07); P(27, 21, 3, 3, PAL.brown07); break;
    case 'frame': P(2, 1, 12, 10, PAL.woodDeep); P(3, 2, 10, 8, PAL.blue19); P(3, 7, 10, 3, PAL.green08); P(9, 3, 2, 2, PAL.gold); P(4, 6, 4, 1, PAL.green16); break;
    case 'teddy': E(8, 13, 5, 6, PAL.brown33); E(8, 7, 5, 4, PAL.tan01); E(4, 3, 2, 2, PAL.brown33); E(12, 3, 2, 2, PAL.brown33); P(6, 6, 1, 1, PAL.outline); P(10, 6, 1, 1, PAL.outline); E(8, 9, 2, 1, PAL.tan29); E(8, 14, 3, 3, PAL.tan29); break;
    case 'bowl': E(8, 7, 7, 6, PAL.blue24); E(8, 9, 6, 4, PAL.blue11); P(6, 8, 4, 3, PAL.yellow03); P(10, 9, 2, 1, PAL.yellow03); P(5, 3, 2, 2, PAL.blue31); P(3, 14, 10, 3, PAL.woodDeep); P(5, 17, 2, 8, PAL.brown13); P(9, 17, 2, 8, PAL.brown13); break;
    case 'clock': E(8, 6, 6, 6, PAL.woodDeep); E(8, 6, 5, 5, PAL.cream19); P(8, 2, 1, 5, PAL.outline); P(8, 6, 3, 1, PAL.outline); P(8, 1, 1, 1, PAL.tomato); break;
  }
  return outline(c);
}
function furnSprite(id, r) {
  const key = id + r; let s = ART.furn.get(key);
  if (!s) { s = r ? mirror(furnSprite(id, 0)) : furnCanvas(FURN_BY[id]); ART.furn.set(key, s); }
  return s;
}

// ---- 아이콘(도구 · 감정) --------------------------------------------------------
function iconCanvas(kind) {
  const [c, x] = mk(18, 18); const { P, E } = pen(x);
  if (kind === 'hand') { P(4, 6, 8, 8, PAL.hand); P(4, 2, 2, 6, PAL.hand); P(6, 1, 2, 6, PAL.hand); P(8, 1, 2, 6, PAL.hand); P(10, 2, 2, 6, PAL.hand); P(12, 6, 2, 4, PAL.hand); P(4, 13, 8, 2, PAL.tan18); P(5, 14, 6, 2, PAL.green09); }
  else if (kind === 'hoe') { P(9, 2, 2, 13, PAL.brown36); P(10, 2, 1, 13, PAL.brown20); P(3, 1, 8, 3, PAL.blue17); P(3, 4, 3, 2, PAL.gray07); P(3, 1, 8, 1, PAL.blue28); }
  else if (kind === 'can') { P(3, 6, 9, 8, PAL.teal04); P(3, 6, 9, 2, PAL.teal05); P(12, 7, 3, 2, PAL.teal03); P(14, 4, 2, 3, PAL.teal03); P(5, 3, 5, 3, PAL.teal03); P(6, 4, 3, 1, PAL.teal04); P(3, 13, 9, 1, PAL.teal01); }
  else if (kind.startsWith('seed')) {
    const ci = +kind[4]; const bag = [PAL.cream09, PAL.red15, PAL.cream04][ci];
    P(3, 4, 10, 11, bag); P(4, 2, 8, 3, shade(bag, -0.12)); P(3, 14, 10, 1, shade(bag, -0.2));
    if (ci === 0) { E(8, 10, 2, 2, PAL.white); P(7, 6, 2, 3, PAL.green11); }
    if (ci === 1) { P(6, 8, 4, 4, PAL.red07); P(7, 7, 2, 1, PAL.green11); }
    if (ci === 2) { E(8, 9, 3, 3, PAL.gold); P(7, 8, 2, 2, PAL.brown10); }
  }
  else if (kind === 'heart') { P(3, 4, 4, 5, PAL.pink02); P(9, 4, 4, 5, PAL.pink02); P(4, 3, 2, 1, PAL.pink02); P(10, 3, 2, 1, PAL.pink02); P(3, 8, 10, 2, PAL.pink02); P(4, 10, 8, 2, PAL.pink02); P(6, 12, 4, 1, PAL.pink02); P(7, 13, 2, 1, PAL.pink02); P(4, 4, 2, 2, PAL.pink07); }
  else if (kind === 'note') { P(5, 11, 4, 3, PAL.blue05); P(8, 3, 2, 10, PAL.blue05); P(8, 3, 5, 2, PAL.blue05); P(12, 3, 1, 4, PAL.blue05); P(6, 11, 1, 1, PAL.blue15); }
  else if (kind === 'wow') { P(7, 2, 3, 8, PAL.brown40); P(7, 12, 3, 3, PAL.brown40); P(8, 2, 1, 6, PAL.yellow07); }
  else if (kind === 'what') { P(5, 3, 6, 2, PAL.teal02); P(10, 4, 2, 4, PAL.teal02); P(7, 8, 3, 2, PAL.teal02); P(7, 12, 3, 3, PAL.teal02); P(4, 4, 2, 2, PAL.teal02); }
  else if (kind === 'wave') { P(5, 6, 7, 7, PAL.hand); P(5, 2, 2, 6, PAL.hand); P(7, 1, 2, 6, PAL.hand); P(9, 2, 2, 5, PAL.hand); P(11, 4, 2, 4, PAL.hand); P(2, 7, 3, 2, PAL.hand); P(13, 1, 1, 3, PAL.gold); P(14, 5, 2, 1, PAL.gold); }
  else if (kind === 'zzz') { P(3, 9, 6, 1, PAL.blue14); P(7, 10, 1, 1, PAL.blue14); P(6, 11, 1, 1, PAL.blue14); P(5, 12, 1, 1, PAL.blue14); P(4, 13, 1, 1, PAL.blue14); P(3, 14, 6, 1, PAL.blue14); P(9, 3, 5, 1, PAL.blue16); P(12, 4, 1, 1, PAL.blue16); P(11, 5, 1, 1, PAL.blue16); P(10, 6, 1, 1, PAL.blue16); P(9, 7, 5, 1, PAL.blue16); }
  return outline(c);
}
const EMOTES = [{ k: 'wave', n: '손 흔들기' }, { k: 'heart', n: '좋아요' }, { k: 'note', n: '흥얼흥얼' }, { k: 'wow', n: '놀람' }, { k: 'what', n: '궁금' }];
function buildArt() {
  ART.tree = [treeCanvas(0), treeCanvas(1), treeCanvas(2)];
  ART.bush = bushCanvas(); ART.rock = rockCanvas(); ART.lamp = lampCanvas(); ART.fountain = fountainCanvas();
  ART.shop = shopCanvas(); ART.board = boardCanvas(); ART.bench = benchCanvas(); ART.bin = binCanvas(); ART.house = houseCanvas();
  ART.soil = [soilCanvas(false), soilCanvas(true)];
  for (let ci = 0; ci < 3; ci++) { ART.crop[ci] = []; for (let s = 0; s <= [3, 4, 5][ci]; s++) ART.crop[ci][s] = cropCanvas(ci, s); }
  ['hand', 'hoe', 'can', 'seed0', 'seed1', 'seed2'].forEach((k) => (ART.icon[k] = iconCanvas(k)));
  [...EMOTES.map((e) => e.k), 'zzz'].forEach((k) => (ART.emo[k] = iconCanvas(k)));
}

// ---- 장면: 마을 광장 · 농장 · 집 안 -----------------------------------------------
function Scene(id, w, h, name) {
  return { id, w, h, name, g: new Uint8Array(w * h).fill(G.GRASS), deco: new Uint8Array(w * h), solid: new Uint8Array(w * h), objs: [], exits: [], acts: [], lights: [], fence: new Uint8Array(w * h), grounds: new Map() };
}
const inb = (sc, x, y) => x >= 0 && y >= 0 && x < sc.w && y < sc.h;
const gAt = (sc, x, y) => (inb(sc, x, y) ? sc.g[y * sc.w + x] : G.VOID);
function rectG(sc, x, y, w, h, t) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.g[j * sc.w + i] = t; }
function rectSolid(sc, x, y, w, h, v = 1) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.solid[j * sc.w + i] = v; }
function ellG(sc, cx, cy, rx, ry, t) { for (let j = 0; j < sc.h; j++) for (let i = 0; i < sc.w; i++) if (((i - cx) / rx) ** 2 + ((j - cy) / ry) ** 2 <= 1) sc.g[j * sc.w + i] = t; }
function obj(sc, o) { sc.objs.push(o); return o; }
function tree(sc, tx, ty, v) {
  obj(sc, { spr: ART.tree[v], x: tx * 16 + 8 - 17, y: ty * 16 + 16 - 43, sy: ty * 16 + 14, sh: [tx * 16 + 8, ty * 16 + 14, 11, 3] });
  rectSolid(sc, tx, ty, 1, 1);
}
function freeAround(sc, x, y, r, ok) { for (let j = y - r; j <= y + r; j++) for (let i = x - r; i <= x + r; i++) { const t = gAt(sc, i, j); if (!ok(t) || (inb(sc, i, j) && sc.solid[j * sc.w + i])) return false; } return true; }
function scatter(sc, seed, n, reserve) {
  const r = mulberry32(seed);
  for (let k = 0; k < n * 6 && n > 0; k++) {
    const x = 1 + Math.floor(r() * (sc.w - 2)), y = 1 + Math.floor(r() * (sc.h - 2));
    if (reserve(x, y) || !freeAround(sc, x, y, 1, (t) => t === G.GRASS)) continue;
    const roll = r();
    if (roll < 0.6) tree(sc, x, y, roll < 0.12 ? 1 : roll < 0.2 ? 2 : 0);
    else if (roll < 0.85) { obj(sc, { spr: ART.bush, x: x * 16 - 3, y: y * 16 + 16 - 17, sy: y * 16 + 13, sh: [x * 16 + 8, y * 16 + 14, 9, 2] }); rectSolid(sc, x, y, 1, 1); }
    else { obj(sc, { spr: ART.rock, x: x * 16 - 1, y: y * 16 + 16 - 13, sy: y * 16 + 12 }); rectSolid(sc, x, y, 1, 1); }
    n--;
  }
}
function borderTrees(sc, seed, gap) {
  const r = mulberry32(seed);
  for (let x = 0; x < sc.w; x++) for (const y of [0, sc.h - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 1 : 0);
  for (let y = 1; y < sc.h - 1; y++) for (const x of [0, sc.w - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 2 : 0);
}
function sprinkleFlowers(sc, seed, p) { const r = mulberry32(seed); for (let i = 0; i < sc.w * sc.h; i++) if (sc.g[i] === G.GRASS && !sc.solid[i] && r() < p) sc.deco[i] = 1; }
function fence(sc, x, y) { sc.fence[y * sc.w + x] = 1; rectSolid(sc, x, y, 1, 1); }

function buildVillage() {
  const sc = Scene('v', 40, 26, '마을 광장');
  rectG(sc, 13, 7, 14, 9, G.STONE);
  rectG(sc, 27, 11, 13, 2, G.PATH); rectG(sc, 19, 16, 2, 4, G.PATH); rectG(sc, 4, 20, 32, 2, G.PATH);
  rectG(sc, 16, 6, 2, 1, G.PATH); rectG(sc, 9, 11, 4, 2, G.PATH);
  ellG(sc, 4.6, 10, 4.3, 3.3, G.WATER);
  // 분수 · 가게 · 게시판 · 가로등 · 긴 의자
  obj(sc, { spr: ART.fountain, x: 18 * 16 - 1, y: 10 * 16 - 3, sy: 13 * 16 - 2, kind: 'fountain', sh: [20 * 16, 13 * 16 - 3, 30, 4] });
  rectSolid(sc, 18, 11, 4, 2); rectSolid(sc, 19, 10, 2, 1);
  obj(sc, { spr: ART.shop, x: 15 * 16 - 1, y: 6 * 16 - 59, sy: 6 * 16 - 1, sh: [17 * 16, 6 * 16 - 2, 32, 3] });
  rectSolid(sc, 15, 3, 4, 3);
  sc.acts.push({ kind: 'shop', x: 15, y: 3, w: 4, h: 4, label: '씨앗 · 가구 가게' });
  obj(sc, { spr: ART.board, x: 23 * 16 - 1, y: 7 * 16 - 36, sy: 7 * 16 - 2, sh: [24 * 16, 7 * 16 - 2, 14, 2] });
  rectSolid(sc, 23, 6, 2, 1);
  sc.acts.push({ kind: 'board', x: 23, y: 5, w: 2, h: 3, label: '마을 게시판' });
  for (const [tx, ty] of [[13, 7], [26, 7], [13, 15], [26, 15], [30, 13], [8, 19]]) {
    obj(sc, { spr: ART.lamp, x: tx * 16 + 2, y: ty * 16 + 16 - 33, sy: ty * 16 + 14, sh: [tx * 16 + 8, ty * 16 + 14, 5, 2] });
    rectSolid(sc, tx, ty, 1, 1); sc.lights.push([tx * 16 + 8, ty * 16 - 9, 46]);
  }
  for (const tx of [15, 23]) { obj(sc, { spr: ART.bench, x: tx * 16 - 1, y: 14 * 16 + 16 - 21, sy: 14 * 16 + 14 }); rectSolid(sc, tx, 14, 2, 1); }
  // 우편함 자리(이웃마다 하나 — 그릴 때 채운다)
  sc.mailSlots = [];
  for (const y of [19, 22]) for (const x of [6, 9, 12, 15, 23, 26, 29, 32]) sc.mailSlots.push([x, y]);
  sc.exits.push({ x: 39, y: 11, w: 1, h: 2, to: 'farm', label: '내 농장으로' });
  borderTrees(sc, 7, (x, y) => (x === 39 && y >= 10 && y <= 13));
  scatter(sc, 11, 30, (x, y) => (x >= 11 && x <= 28 && y >= 2 && y <= 17) || (y >= 17 && y <= 23) || (x >= 27 && y >= 9 && y <= 14));
  sprinkleFlowers(sc, 5, 0.07);
  return sc;
}
const FIELD = { x: 12, y: 8, w: 12, h: 7 };
function buildFarm() {
  const sc = Scene('f', 28, 20, '농장');
  rectG(sc, FIELD.x, FIELD.y, FIELD.w, FIELD.h, G.FIELD);
  rectG(sc, 0, 10, 11, 2, G.PATH); rectG(sc, 5, 7, 2, 3, G.PATH);
  ellG(sc, 4.5, 15.6, 3.4, 2.4, G.WATER);
  obj(sc, { spr: ART.house, x: 3 * 16 - 1, y: 2 * 16 - 1, sy: 7 * 16 - 1, kind: 'house', sh: [6 * 16, 7 * 16, 46, 3] });
  rectSolid(sc, 3, 2, 6, 5); sc.solid[6 * sc.w + 5] = 0;
  sc.lights.push([3 * 16 + 19, 2 * 16 + 58, 30], [3 * 16 + 71, 2 * 16 + 58, 30]);
  obj(sc, { spr: ART.bin, x: 9 * 16 - 5, y: 7 * 16 - 21, sy: 7 * 16 - 2, sh: [9 * 16 + 8, 7 * 16 - 2, 11, 2] });
  rectSolid(sc, 9, 6, 1, 1);
  sc.acts.push({ kind: 'bin', x: 9, y: 6, w: 1, h: 1, label: '출하 상자' });
  for (let x = 11; x <= 24; x++) { fence(sc, x, 7); fence(sc, x, 15); }
  for (let y = 8; y <= 14; y++) { fence(sc, 24, y); if (y < 10 || y > 11) fence(sc, 11, y); }
  sc.exits.push({ x: 0, y: 10, w: 1, h: 2, to: 'village', label: '마을로' });
  sc.exits.push({ x: 5, y: 6, w: 1, h: 1, to: 'house', label: '집 안으로' });
  obj(sc, { spr: ART.lamp, x: 7 * 16 + 2, y: 8 * 16 + 16 - 33, sy: 8 * 16 + 14 }); rectSolid(sc, 7, 8, 1, 1); sc.lights.push([7 * 16 + 8, 8 * 16 - 9, 40]);
  for (const [x, y] of [[2, 7], [9, 3], [10, 4]]) { obj(sc, { spr: ART.bush, x: x * 16 - 3, y: y * 16 + 16 - 17, sy: y * 16 + 13 }); rectSolid(sc, x, y, 1, 1); }
  borderTrees(sc, 3, (x, y) => x === 0 && y >= 9 && y <= 12);
  scatter(sc, 9, 10, (x, y) => (x >= 1 && x <= 11 && y >= 1 && y <= 12) || (x >= 10 && x <= 25 && y >= 6 && y <= 16));
  sprinkleFlowers(sc, 13, 0.05);
  return sc;
}
const ROOM = { x: 1, y: 2, w: 10, h: 6 };
function buildHouse() {
  const sc = Scene('h', 12, 9, '집 안');
  sc.g.fill(G.FLOOR); rectG(sc, 1, 0, 10, 2, G.WALL);
  rectG(sc, 0, 0, 1, 9, G.SIDE); rectG(sc, 11, 0, 1, 9, G.SIDE); rectG(sc, 1, 8, 10, 1, G.SIDE); rectG(sc, 5, 8, 2, 1, G.MAT);
  rectSolid(sc, 0, 0, 12, 2); rectSolid(sc, 0, 0, 1, 9); rectSolid(sc, 11, 0, 1, 9); rectSolid(sc, 1, 8, 4, 1); rectSolid(sc, 7, 8, 4, 1);
  sc.exits.push({ x: 5, y: 8, w: 2, h: 1, to: 'farmDoor', label: '밖으로' });
  sc.indoor = true;
  return sc;
}

// 땅 그림은 장면마다 미리 한 장으로 굽고(물결 세 장) 그릴 때는 통째로 붙인다.
function bakeGround(sc, f, style) {
  const key = f + ':' + (style ? style.join('') : '');
  let cv = sc.grounds.get(key); if (cv) return cv;
  const [c, x] = mk(sc.w * 16, sc.h * 16);
  for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
    const t = sc.g[ty * sc.w + tx], px = tx * 16, py = ty * 16;
    const r = mulberry32(tx * 7919 + ty * 104729 + sc.w);
    const nb = (dx, dy) => gAt(sc, tx + dx, ty + dy);
    if (t === G.GRASS) { pGrass(x, px, py, r, false); if (sc.deco[ty * sc.w + tx]) pFlowers(x, px, py, r); }
    else if (t === G.FIELD) pGrass(x, px, py, r, true);
    else if (t === G.PATH) pPath(x, px, py, r, nb);
    else if (t === G.STONE) pStone(x, px, py, r, nb);
    else if (t === G.WATER) pWater(x, px, py, r, nb, f);
    else if (t === G.FLOOR) pFloor(x, px, py, tx, ty, style[1]);
    else if (t === G.WALL) pWall(x, px, py, tx, ty, style[0]);
    else if (t === G.SIDE) { R(x, px, py, 16, 16, PAL.brown05); R(x, px, py, 16, 2, PAL.brown17); if (tx === 0) R(x, px + 14, py, 2, 16, PAL.brown17); if (tx === sc.w - 1) R(x, px, py, 2, 16, PAL.brown17); }
    else if (t === G.MAT) { R(x, px, py, 16, 16, PAL.brown05); R(x, px + 1, py + 2, 14, 12, PAL.brown27); for (let k = 4; k < 14; k += 3) R(x, px + 1, py + k, 14, 1, PAL.brown39); }
  }
  sc.grounds.set(key, c); return c;
}

// 길 찾기(4방향 A*) — 장면이 작아 열린 목록은 그냥 훑는다.
function findPath(sc, sx, sy, gx, gy, blocked) {
  const W = sc.w, N = W * sc.h; if (!inb(sc, gx, gy) || !inb(sc, sx, sy)) return null;
  const start = sy * W + sx, goal = gy * W + gx; if (start === goal) return [];
  const gs = new Float32Array(N).fill(1e9), came = new Int32Array(N).fill(-1), closed = new Uint8Array(N);
  const hh = (i) => Math.abs((i % W) - gx) + Math.abs(((i / W) | 0) - gy);
  const open = [start]; gs[start] = 0; let it = 0;
  while (open.length && it++ < 4000) {
    let bi = 0, bf = 1e9;
    for (let k = 0; k < open.length; k++) { const f = gs[open[k]] + hh(open[k]); if (f < bf) { bf = f; bi = k; } }
    const cur = open[bi]; open[bi] = open[open.length - 1]; open.pop();
    if (cur === goal) { const out = []; let c = cur; while (c !== start) { out.push([c % W, (c / W) | 0]); c = came[c]; } return out.reverse(); }
    closed[cur] = 1; const cx = cur % W, cy = (cur / W) | 0;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = cx + dx, ny = cy + dy; if (!inb(sc, nx, ny)) continue; const ni = ny * W + nx;
      if (closed[ni] || blocked(nx, ny)) continue;
      const g2 = gs[cur] + 1; if (g2 < gs[ni]) { if (gs[ni] >= 1e9) open.push(ni); gs[ni] = g2; came[ni] = cur; }
    }
  }
  return null;
}

// ---- 농사 · 집 · 저장 ----------------------------------------------------------
const CROPS = [
  { n: '무', days: 3, seed: 10, sell: 35 },
  { n: '딸기', days: 4, seed: 20, sell: 60, regrow: 3 },
  { n: '해바라기', days: 5, seed: 30, sell: 110 },
];
const FW = FIELD.w, FH = FIELD.h, FN = FW * FH;
// 밭 한 칸 = 정수 하나: 1칸째 비트 갈림, 2칸째 물, 3 ~ 4칸째 작물(0 없음), 5 ~ 7칸째 자란 단계
const tTill = (v) => v & 1, tWet = (v) => (v >> 1) & 1, tCrop = (v) => ((v >> 2) & 3) - 1, tStage = (v) => (v >> 4) & 7;
const mkTile = (till, wet, crop, stage) => (till ? 1 : 0) | (wet ? 2 : 0) | ((crop + 1) << 2) | (stage << 4);
const ripe = (v) => tCrop(v) >= 0 && tStage(v) >= CROPS[tCrop(v)].days;
function encFarm(t) { let s = ''; for (const v of t) s += B64[v >> 6] + B64[v & 63]; return s; }
function decFarm(s) {
  if (typeof s !== 'string' || s.length !== FN * 2) return null;
  const out = new Array(FN);
  for (let i = 0; i < FN; i++) {
    const a = B64.indexOf(s[i * 2]), b = B64.indexOf(s[i * 2 + 1]); if (a < 0 || b < 0) return null;
    const v = a * 64 + b; if (v > 127) return null;
    const c = tCrop(v); if (c >= 0 && tStage(v) > CROPS[c].days) return null;
    out[i] = v;
  }
  return out;
}
function growDay(t, rainy) {
  let n = 0;
  for (let i = 0; i < t.length; i++) {
    const v = t[i]; if (!tTill(v)) continue; const c = tCrop(v);
    if (c >= 0 && (tWet(v) || rainy) && tStage(v) < CROPS[c].days) { t[i] = mkTile(1, 0, c, tStage(v) + 1); n++; }
    else t[i] = v & ~2;
  }
  return n;
}
// 집 하나에 둘 수 있는 가구 수 — 놓기 · 보내기 · 받기 · 저장 모두 이 한 값을 쓴다
const HOUSE_MAX = 60;
function encHouse(h) { return B64[h.w] + B64[h.f] + h.items.map((it) => B64[FURN_BY[it.t].i] + B64[it.x] + B64[it.y] + B64[it.r]).join(''); }
// 놓기 규칙(방 안 · 같은 층 겹침 · 문 앞 · 개수)을 하나씩 다시 적용해 통과한 것만 남긴다. 떨어진 것은 drop 으로.
function settleItems(list, drop) {
  const house = { items: [] };
  for (const it of list) {
    if (house.items.length < HOUSE_MAX && canPlace(house, it.t, it.x, it.y)) house.items.push(it); else if (drop) drop(it);
  }
  return house.items;
}
// 남이 보낸 집 모습은 믿지 않는다 — 꼴이 틀리면 통째로 버리고, 꼴이 맞으면 규칙에 안 맞는 가구만 뺀다.
function decHouse(s) {
  if (typeof s !== 'string' || s.length < 2 || (s.length - 2) % 4 || s.length > 2 + 4 * HOUSE_MAX) return null;
  const w = B64.indexOf(s[0]), f = B64.indexOf(s[1]);
  if (w < 0 || w >= WALLS.length || f < 0 || f >= FLOORS.length) return null;
  const items = [];
  for (let k = 2; k < s.length; k += 4) {
    const t = B64.indexOf(s[k]), x = B64.indexOf(s[k + 1]), y = B64.indexOf(s[k + 2]), r = B64.indexOf(s[k + 3]);
    if (t < 0 || t >= FURN.length || x < 0 || x > 11 || y < 0 || y > 8 || (r !== 0 && r !== 1)) return null;
    items.push({ t: FURN[t].id, x, y, r });
  }
  return { w, f, items: settleItems(items) };
}
function inRoom(f, x, y) {
  if (f.layer === 'wall') return y === 1 && x >= 1 && x + f.w <= 11;
  return x >= ROOM.x && y >= ROOM.y && x + f.w <= ROOM.x + ROOM.w && y + f.h <= ROOM.y + ROOM.h;
}
const DOOR_FRONT = [[5, 7], [6, 7]];
function canPlace(house, id, x, y, skip, pbox) {
  const f = Object.prototype.hasOwnProperty.call(FURN_BY, id) ? FURN_BY[id] : null; if (!f || !inRoom(f, x, y)) return false;
  const hit = (ax, ay, aw, ah, bx, by, bw, bh) => ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
  for (const it of house.items) {
    if (it === skip) continue; const g = FURN_BY[it.t];
    if (g.layer === f.layer && hit(x, y, f.w, f.h, it.x, it.y, g.w, g.h)) return false;
  }
  if (f.layer === 'solid') {
    for (const [dx, dy] of DOOR_FRONT) if (hit(x, y, f.w, f.h, dx, dy, 1, 1)) return false;
    if (pbox) for (const [px, py] of pbox) if (hit(x, y, f.w, f.h, px, py, 1, 1)) return false;
  }
  return true;
}
function itemAt(house, tx, ty) {
  const order = ['solid', 'wall', 'floor'];
  for (const layer of order) for (let k = house.items.length - 1; k >= 0; k--) {
    const it = house.items[k], f = FURN_BY[it.t];
    if (f.layer === layer && tx >= it.x && tx < it.x + f.w && ty >= it.y && ty < it.y + f.h) return it;
  }
  return null;
}
function houseSolid(house) {
  const s = new Set();
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') continue; for (let j = 0; j < f.h; j++) for (let i = 0; i < f.w; i++) s.add((it.y + j) * 12 + it.x + i); }
  return s;
}
function defaultHouse() {
  return { w: 0, f: 0, items: [
    { t: 'rug', x: 4, y: 4, r: 0 }, { t: 'bed', x: 8, y: 2, r: 0 }, { t: 'shelf', x: 1, y: 2, r: 0 }, { t: 'table', x: 4, y: 5, r: 0 },
    { t: 'chair', x: 6, y: 5, r: 1 }, { t: 'lamp', x: 7, y: 2, r: 0 }, { t: 'sofa', x: 1, y: 7, r: 0 }, { t: 'frame', x: 3, y: 1, r: 0 }, { t: 'plant', x: 10, y: 7, r: 0 },
  ] };
}
function defaultFarm() {
  const t = new Array(FN).fill(0); const put = (x, y, v) => (t[y * FW + x] = v);
  for (let x = 1; x <= 4; x++) put(x, 1, mkTile(1, 0, 0, 3));
  for (let x = 1; x <= 3; x++) put(x, 3, mkTile(1, 1, 1, 2));
  put(4, 3, mkTile(1, 1, 1, 4));
  for (let x = 1; x <= 2; x++) put(x, 5, mkTile(1, 0, 2, 1));
  for (let x = 6; x <= 9; x++) put(x, 1, mkTile(1, 0, -1, 0));
  for (let x = 6; x <= 8; x++) put(x, 3, mkTile(1, 1, -1, 0));
  return { day: dayNow(), t };
}
function defaultSave() {
  return { v: 1, look: randomLook(), coins: 150, seeds: [5, 3, 2], crops: [0, 0, 0], inv: { chair: 1, teddy: 1 }, house: defaultHouse(), farm: defaultFarm() };
}
// 저장된 것을 믿지 않고 하나씩 다시 맞춘다.
function fixSave(s) {
  const d = defaultSave(); if (!s || typeof s !== 'object' || s.v !== 1) return d;
  const num = (v, def) => (Number.isFinite(v) && v >= 0 ? Math.floor(v) : def);
  const out = { v: 1, look: validLook(s.look) ? s.look : d.look, coins: num(s.coins, d.coins) };
  out.seeds = [0, 1, 2].map((i) => num(s.seeds && s.seeds[i], d.seeds[i]));
  out.crops = [0, 1, 2].map((i) => num(s.crops && s.crops[i], 0));
  out.inv = {}; if (s.inv && typeof s.inv === 'object') for (const f of FURN) { const n = num(s.inv[f.id], 0); if (n) out.inv[f.id] = n; }
  out.house = fixHouse(s.house, out.inv) || d.house;
  const ft = s.farm && Array.isArray(s.farm.t) && decFarm(encFarmSafe(s.farm.t));
  out.farm = ft ? { day: Math.min(num(s.farm.day, dayNow()), dayNow()), t: ft } : d.farm;
  return out;
}
// 내 저장의 집: 벽지 · 바닥이 틀리면 기본 집, 가구는 하나씩 — 규칙에 안 맞거나 개수를 넘는 것은 창고로 돌려준다
function fixHouse(h, inv) {
  if (!h || typeof h !== 'object' || !Array.isArray(h.items)) return null;
  if (!Number.isInteger(h.w) || h.w < 0 || h.w >= WALLS.length || !Number.isInteger(h.f) || h.f < 0 || h.f >= FLOORS.length) return null;
  const ok = (it) => it && typeof it === 'object' && Object.prototype.hasOwnProperty.call(FURN_BY, it.t) && Number.isInteger(it.x) && Number.isInteger(it.y) && (it.r === 0 || it.r === 1);
  const list = h.items.filter(ok).map((it) => ({ t: it.t, x: it.x, y: it.y, r: it.r }));
  const items = settleItems(list, (it) => (inv[it.t] = (inv[it.t] || 0) + 1));
  return { w: h.w, f: h.f, items };
}
function encFarmSafe(t) { try { return t.length === FN && t.every((v) => Number.isInteger(v) && v >= 0 && v < 128) ? encFarm(t) : ''; } catch { return ''; } }

// ---- 통로: 커뮤니티 화면(부모 문서)이 쥔 마을 방 위에 얹는다 ----------------------------
// 부모가 이 문서를 띄우기 전에 window.capaVillage 를 세운다. 보내는 것은 「내 상태 한 덩이」(presence), 받는 것은
// 「이웃마다 상태 한 덩이」(Peer). 이름 · 사람 열쇠(by) · 우편함 번호(sid)는 허브가 찍은 값만 쓴다.
const BRIDGE = (() => { try { const p = window.parent; return p && p !== window && p.capaVillage ? p.capaVillage : null; } catch { return null; } })();
// 부모 쪽이 던져도 게임은 돈다
function bridgeCall(fn, fallback) { try { return fn(); } catch { return fallback; } }
// 허브 한도: 합친 상태 4096 바이트 · 보내기 초당 12 아래(100ms 간격) · 새 말은 통 셋에 0.7초마다 하나 · 말 한 줄 80자
const PRES_MAX = 4096, SEND_GAP = 100, SAY_TOKENS = 3, SAY_REFILL = 700, SAY_MAX = 80, NAME_MAX = 12, MAIL_SLOTS = 16;
// 장면 열쇠: 'v'(마을) · 'f:<사람 열쇠>'(농장) · 'h:<사람 열쇠>'(집)
const SC_MAX = 2 + 64;
// 몇 초마다 내 상태를 다 다시 보낸다 — 허브가 빈도로 버린 고침(장면 · 밭 · 집)이 그 칸이 다시 바뀔 때까지 이웃에게 어긋나 남지 않게.
// 바뀐 것 없는 다시 보냄은 허브가 이웃에게 퍼뜨리지 않는다
const PRES_REFRESH = 5000;
const NET = { connected: false, myPeer: null, peers: new Map(), last: {}, lastSendT: -1e9, fullT: -1e9, heard: new Map(), unsub: [], ownerLeft: null };
function numOr(v, d) { return Number.isFinite(v) ? v : d; }
const validSc = (sc) => typeof sc === 'string' && (sc === 'v' || (sc.length > 2 && sc.length <= SC_MAX && (sc[0] === 'f' || sc[0] === 'h') && sc[1] === ':'));
function sanitizePres(r) {
  if (!r || typeof r !== 'object' || r.v !== 1) return null;
  const sc = validSc(r.sc) ? r.sc : 'v';
  const dims = sc === 'v' ? [40, 26] : sc[0] === 'f' ? [28, 20] : [12, 9];
  const o = {
    lk: validLook(r.lk) ? r.lk : '00000', sc,
    x: clamp(numOr(r.x, 0), 0, dims[0] * 16), y: clamp(numOr(r.y, 0), 0, dims[1] * 16),
    d: [0, 1, 2, 3].includes(r.d) ? r.d : 0, m: r.m ? 1 : 0,
    fa: typeof r.fa === 'string' ? r.fa.slice(0, FN * 2) : '', ho: typeof r.ho === 'string' ? r.ho.slice(0, 2 + 4 * HOUSE_MAX) : '',
  };
  // 말은 마지막 셋을 함께 싣는다 — 받는 쪽이 잠깐 멈춰 있어도 사이 말을 잃지 않게
  if (Array.isArray(r.sy)) o.sy = r.sy.slice(-3).map((s) => (s && typeof s === 'object' && Number.isFinite(s.i) ? { i: s.i, m: cleanText(s.m, SAY_MAX).trim(), t: numOr(s.t, 0) } : null)).filter((s) => s && s.m);
  if (r.em && typeof r.em === 'object' && Number.isFinite(r.em.i) && EMOTES.some((e) => e.k === r.em.k)) o.em = { i: r.em.i, k: r.em.k };
  if (r.ac && typeof r.ac === 'object' && Number.isFinite(r.ac.i) && Number.isInteger(r.ac.k) && r.ac.k >= 0 && r.ac.k < 6) o.ac = { i: r.ac.i, k: r.ac.k };
  return o;
}
// 허브가 재는 바이트보다 작게 잡지 않는다 — ASCII 밖 글자는 모두 \uXXXX(6바이트)로 친다
function presBytes(p) { try { return JSON.stringify(p).replace(/[^\x20-\x7e]/g, '______').length; } catch { return PRES_MAX + 1; } }
function myPresence() {
  const p = { v: 1, sid: S.sidNum, lk: S.save.look, sc: S.sceneKey, x: Math.round(S.me.x), y: Math.round(S.me.y), d: S.me.dir, m: S.me.moving ? 1 : 0, fa: S.farmEnc, ho: S.houseEnc };
  // 말은 1분까지만 싣는다 — presence 는 모두에게 보이니까. null 이면 방에서 지운다
  const says = S.says.filter((s) => Date.now() - s.t < 60000);
  p.sy = says.length ? says : null; if (S.emo) p.em = S.emo; if (S.ac) p.ac = S.ac;
  // 한도를 넘으면 오래된 말부터 덜어 낸다(허브는 넘는 고침을 말없이 버린다)
  while (p.sy && presBytes(p) > PRES_MAX) { p.sy = p.sy.length > 1 ? p.sy.slice(1) : null; }
  return p;
}
// 바뀐 칸만 보낸다. 허브가 버린 고침은 알 길이 없으니 한도 안에서만 보내고, 몇 초마다 다 다시 보낸다 — 간격은 force 여도 지킨다
function netTick() {
  if (!BRIDGE || !NET.connected || !S.save) return;
  const t = performance.now(); if (t - NET.lastSendT < SEND_GAP) return;
  const p = myPresence(); if (presBytes(p) > PRES_MAX) return;
  if (t - NET.fullT >= PRES_REFRESH) { NET.last = {}; NET.fullT = t; }
  const patch = {}; let n = 0;
  for (const k in p) { const v = JSON.stringify(p[k]); if (NET.last[k] !== v) { patch[k] = p[k]; NET.last[k] = v; n++; } }
  if (!n) return;
  NET.lastSendT = t;
  bridgeCall(() => BRIDGE.room.presence(patch));
}
// 들은 말 열쇠 — 보낸 게임이 지은 번호 · 시각 · 글(허브는 고치지 않는다). 사람 열쇠(by)는 서버가 다시 뜨면 바뀌므로 쓰지 않는다
const heardKey = (s) => s.i + '|' + s.t + '|' + s.m;
// 구경하던 집 · 농장 주인이 떠난 뒤 같은 아이디가 곧 다시 오면(서버가 다시 떠 by 가 바뀜) 그 사람으로 장면 주인을 옮긴다
const OWNER_BACK_MS = 15000;
function followOwner(e) {
  const gone = NET.ownerLeft;
  if (!gone || !S.owner || S.owner === S.sid || e.key === S.owner || !e.name || e.name !== gone.name) return;
  if (performance.now() - gone.at > OWNER_BACK_MS) { NET.ownerLeft = null; return; }
  NET.ownerLeft = null; S.owner = e.key; S.sceneKey = S.sceneKey[0] + ':' + e.key; S.ownerGone = 0; S.peopleDirty = true; UI.where();
}
function onPeers(ch) {
  if (!ch || typeof ch !== 'object') return;
  for (const p of Array.isArray(ch.left) ? ch.left : []) {
    if (!p || typeof p.peer !== 'string') continue;
    const gone = NET.peers.get(p.peer);
    if (gone && S.owner && S.owner !== S.sid && gone.key === S.owner && gone.name) NET.ownerLeft = { name: gone.name, at: performance.now() };
    NET.peers.delete(p.peer);
  }
  const seen = [...(Array.isArray(ch.joined) ? ch.joined : []), ...(Array.isArray(ch.updated) ? ch.updated : [])];
  for (const p of seen) {
    if (!p || typeof p !== 'object' || typeof p.peer !== 'string' || p.peer === NET.myPeer || p.isMe) continue;
    let e = NET.peers.get(p.peer);
    if (!e) { e = { peer: p.peer, rx: 0, ry: 0, p: null, farm: null, house: null, emo: null, bubble: null, act: null, tok: SAY_TOKENS, tokT: performance.now() }; NET.peers.set(p.peer, e); }
    e.by = typeof p.by === 'string' && p.by ? p.by : null; e.key = e.by || 'peer:' + p.peer;
    e.name = cleanText(p.name, NAME_MAX).trim();
    e.sid = Number.isInteger(p.sid) && p.sid >= 0 && p.sid < MAIL_SLOTS ? p.sid : -1;
    followOwner(e);
    const pr = sanitizePres(p.presence);
    if (!pr) { e.p = null; continue; }
    const prev = e.p; e.p = pr;
    if (!prev || prev.sc !== pr.sc || Math.hypot(prev.x - pr.x, prev.y - pr.y) > 96) { e.rx = pr.x; e.ry = pr.y; }
    if (pr.sy) for (const s of pr.sy) {
      // 같은 말은 한 번만 — 다시 붙어 새 peer 로 와도 · 서버가 다시 떠 by 가 바뀌어도 다시 보이지 않는다. 기억은 받는 쪽 시계로 2분
      const k = heardKey(s); if (NET.heard.has(k)) continue; NET.heard.set(k, Date.now());
      // 처음 보는 사람의 지난 말은 15초 안 것만
      if (!prev && Math.abs(Date.now() - s.t) >= 15000) continue;
      // 한 사람 말은 0.7초에 한 줄, 몰아서 셋까지만 보인다(넘친 것은 건너뜀)
      const now = performance.now(); e.tok = Math.min(SAY_TOKENS, e.tok + (now - e.tokT) / SAY_REFILL); e.tokT = now;
      if (e.tok >= 1) { e.tok -= 1; heardSay(e, s.m); }
    }
    if (pr.em && prev && (!prev.em || prev.em.i !== pr.em.i)) e.emo = { k: pr.em.k, until: performance.now() + 2600 };
    if (pr.ac && prev && (!prev.ac || prev.ac.i !== pr.ac.i)) e.act = { k: pr.ac.k, until: performance.now() + 260 };
    if (!prev || pr.fa !== prev.fa) e.farm = decFarm(pr.fa);
    if (!prev || pr.ho !== prev.ho) {
      e.house = decHouse(pr.ho);
      // 구경 중인 집이 바뀌면 부딪힘도 다시 — 가구가 내 위에 놓이면 비켜 선다
      if (S.scene === SC.h && S.owner === e.key) { S.houseSolid = houseSolid(e.house || { items: [] }); unstick(); }
    }
  }
  UI.people();
}
// 들은 말은 2분 뒤 잊되, 남아 있는 이웃의 지금 상태가 아직 그 말을 싣고 있으면 잊지 않는다
// (손을 놓은 이웃의 지난 말이 오래 숨었다 돌아온 뒤 다시 보이지 않게)
function forgetHeard() {
  const now = Date.now(), carried = new Set();
  for (const e of NET.peers.values()) if (e.p && e.p.sy) for (const s of e.p.sy) carried.add(heardKey(s));
  for (const [k, t] of NET.heard) if (now - t > 120000 && !carried.has(k)) NET.heard.delete(k);
}
// 나: 사람 열쇠(by) · 아이디 · 우편함 번호는 다시 붙을 때마다 다시 읽는다(허브가 다시 뜨면 바뀔 수 있다)
function syncMe() {
  const m = bridgeCall(() => BRIDGE.me(), null); if (!m || typeof m !== 'object') return;
  if (typeof m.peer === 'string') NET.myPeer = m.peer;
  S.name = cleanText(m.name, NAME_MAX).trim() || S.name;
  S.sidNum = Number.isInteger(m.sid) && m.sid >= 0 && m.sid < MAIL_SLOTS ? m.sid : -1;
  const key = typeof m.by === 'string' && m.by && m.by.length <= SC_MAX - 2 ? m.by : S.sid;
  if (key !== S.sid) {
    const old = S.sid; S.sid = key;
    if (S.owner === old) { S.owner = key; S.sceneKey = S.sceneKey[0] + ':' + key; }
  }
  if (S.saveKey && m.saveKey !== S.saveKey) { S.saveKey = null; store.ok = false; UI.sys('다른 사람으로 바뀌었어요 — 커뮤니티 화면을 다시 열어 주세요.'); }
  S.peopleDirty = true; if (S.scene) UI.where();
}
function onConnection(v) {
  NET.connected = !!v;
  // 다시 붙으면 다 보낸다 — 끊긴 동안 방이 내 상태를 잊었다
  if (NET.connected) { syncMe(); NET.last = {}; NET.lastSendT = -1e9; NET.fullT = performance.now(); netTick(); }
  UI.net();
}
function netInit() {
  const r = BRIDGE.room;
  for (const off of [bridgeCall(() => r.onConnection(onConnection), null), bridgeCall(() => r.onPeers(onPeers), null), bridgeCall(() => BRIDGE.onHidden(onHidden), null)]) if (typeof off === 'function') NET.unsub.push(off);
}
function netClose() { for (const off of NET.unsub.splice(0)) bridgeCall(off); }
const nameOf = (e) => e.name || '이웃';
const myName = () => S.name || '나';
function heardSay(e, m) {
  e.bubble = { m, until: performance.now() + Math.min(9000, 3500 + m.length * 120) };
  const where = e.p && e.p.sc !== S.sceneKey ? sceneLabelOf(e.p.sc) : '';
  UI.log(nameOf(e), m, where, true);
}

// ---- 판 상태 ---------------------------------------------------------------
// sid: 내 사람 열쇠(허브의 by — 장면 열쇠 'f:<sid>' · 'h:<sid>' 에 쓴다), sidNum: 우편함 번호(0 ~ 15, 없으면 -1)
const S = {
  sid: 'me', sidNum: -1, name: '', saveKey: null, save: null,
  scene: null, owner: null, sceneKey: '', farmEnc: '', houseEnc: '',
  me: { x: 0, y: 0, dir: 0, moving: false, anim: 0, path: null, pending: null, stuck: 0, act: null, emo: null, bubble: null },
  // 말 번호는 다시 열어도 앞 번호보다 크게(받는 쪽이 사람 · 번호로 겹친 말을 거른다)
  tool: 0, says: [], sayId: Date.now(), sayTok: SAY_TOKENS, sayTokT: 0, emo: null, emoId: 0, ac: null, acId: 0,
  deco: { on: false, hold: null }, hover: null, fx: [], floats: [], cool: 0, dirty: false,
  mail: [], mailSolid: new Set(), houseSolid: new Set(), drawn: 0, hidden: false, raf: 0, slowT: 0, actT: -1e9,
};
const TOOLS = [{ k: 'hand', n: '손' }, { k: 'hoe', n: '괭이' }, { k: 'can', n: '물뿌리개' }, { k: 'seed0', n: '무 씨앗', seed: 0 }, { k: 'seed1', n: '딸기 씨앗', seed: 1 }, { k: 'seed2', n: '해바라기 씨앗', seed: 2 }];
const SC = {};
function sceneLabelOf(key) {
  if (key === 'v') return '마을 광장';
  const owner = key.slice(2), f = key[0] === 'f';
  if (owner === S.sid) return f ? '내 농장' : '내 집';
  const e = ownerEntry(owner);
  return (e ? nameOf(e) : '이웃') + (f ? '네 농장' : '네 집');
}
// 주인은 허브가 찍은 사람 열쇠(by)로만 찾는다 — 이웃이 스스로 적는 장면 열쇠로 남의 집 행세를 할 수 없다
function ownerEntry(owner) {
  for (const e of NET.peers.values()) if (e.p && e.key === owner) return e;
  return null;
}
// 주인이 잠깐 안 보여도(다시 붙는 중) 마지막으로 받은 모습을 보여 준다
function viewedFarm() { if (S.owner === S.sid) return S.save.farm.t; const e = ownerEntry(S.owner); if (e && e.farm) S.lastFarm = e.farm; return (e && e.farm) || S.lastFarm || null; }
function viewedHouse() { if (S.owner === S.sid) return S.save.house; const e = ownerEntry(S.owner); if (e && e.house) S.lastHouse = e.house; return (e && e.house) || S.lastHouse || null; }
function blockedIn(sc, x, y) {
  if (!inb(sc, x, y)) return true;
  const i = y * sc.w + x; if (sc.solid[i] || sc.g[i] === G.WATER) return true;
  if (sc === SC.v && S.mailSolid.has(i)) return true;
  if (sc === SC.h && S.houseSolid.has(i) && !onExit(sc, x, y)) return true;
  return false;
}
const blocked = (x, y) => blockedIn(S.scene, x, y);
function everyoneHere() {
  const out = [];
  for (const e of NET.peers.values()) if (e.p && e.p.sc === S.sceneKey) out.push(e);
  return out;
}

// ---- 그리기 ----------------------------------------------------------------
const cv = $('#cv'); const ctx = cv.getContext('2d');
const V = { S: 3, cw: 1, ch: 1, dpr: 1, camX: 0, camY: 0, vw: 1, vh: 1, insL: 0, insB: 0 };
const LC = document.createElement('canvas'); const lx = LC.getContext('2d');
function resize() {
  const r = cv.getBoundingClientRect(); V.dpr = Math.min(window.devicePixelRatio || 1, 2);
  V.cw = Math.max(1, Math.round(r.width * V.dpr)); V.ch = Math.max(1, Math.round(r.height * V.dpr));
  cv.width = V.cw; cv.height = V.ch;
  const css = clamp(Math.floor(Math.min(r.width / 300, r.height / 190)), 2, 4);
  V.S = Math.max(2, Math.round(css * V.dpr));
  LC.width = Math.ceil(V.cw / 4); LC.height = Math.ceil(V.ch / 4);
  measureInsets(); snapCamera();
}
// 아래 띠(말하기 · 도구)와 펼친 꾸미기 판이 가리는 만큼을 빼고 그 나머지 가운데에 장면을 둔다
function measureInsets() {
  const st = $('#stage').getBoundingClientRect(); let top = st.bottom, right = st.left;
  for (const id of ['#hotbar', '#sayForm']) { const r = $(id).getBoundingClientRect(); if (r.height) top = Math.min(top, r.top); }
  $('#stage').style.setProperty('--botH', Math.max(0, st.bottom - top) + 'px');
  // 좁은 화면에서 펼친 꾸미기 판은 아래 띠 위에 붙고(그만큼 위로), 넓으면 왼쪽에 선다(그만큼 오른쪽으로)
  const d = $('#deco');
  if (!d.hidden && d.classList.contains('open')) { const r = d.getBoundingClientRect(); if (matchMedia('(max-width:760px)').matches) top = Math.min(top, r.top); else right = Math.max(right, r.right + 8); }
  const k = V.dpr / V.S; V.insB = Math.max(0, st.bottom - top) * k; V.insL = Math.max(0, right - st.left) * k;
  cv.dataset.ins = V.insL.toFixed(2) + ',' + V.insB.toFixed(2);
}
function camTarget() {
  const sc = S.scene; V.vw = V.cw / V.S; V.vh = V.ch / V.S; const W = sc.w * 16, H = sc.h * 16;
  const aw = Math.max(16, V.vw - V.insL), ah = Math.max(16, V.vh - V.insB);
  // 꾸미는 동안은 사람 대신 방 안(벽 줄 ~ 문 앞 줄) 가운데를 본다 — 누르는 대로 놓이니 카메라가 따라 움직일 일이 없어서
  const deco = S.deco.on && sc === SC.h, fx = deco ? sc.w * 8 : S.me.x, fy = deco ? 84 : S.me.y;
  const tx = W > aw ? clamp(fx - V.insL - aw / 2, -V.insL, W - V.vw) : (W - aw) / 2 - V.insL;
  const ty = H > ah ? clamp(fy - 12 - ah / 2, 0, H - ah) : (H - ah) / 2;
  return [tx, ty];
}
function snapCamera() { if (!S.scene) return; const [x, y] = camTarget(); V.camX = x; V.camY = y; }
const toScreen = (wx, wy) => [(wx - V.camX) * V.S, (wy - V.camY) * V.S];
function frameOf(e) { return e.m || e.moving ? [1, 0, 2, 0][Math.floor(e.anim || 0) % 4] : 0; }
const FACE_DX = [0, 0, -12, 12], FACE_DY = [5, -19, -6, -6];

function draw(t) {
  const sc = S.scene; const Sx = V.S;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = sc.indoor ? PAL.indoorBg : PAL.outdoorBg; ctx.fillRect(0, 0, V.cw, V.ch);
  const ox = Math.round(V.camX * Sx), oy = Math.round(V.camY * Sx);
  ctx.setTransform(Sx, 0, 0, Sx, -ox, -oy);
  const house = sc.indoor ? viewedHouse() || { w: 0, f: 0, items: [] } : null;
  const wf = Math.floor(t / 420) % 3;
  ctx.drawImage(bakeGround(sc, sc.indoor ? 0 : wf, house ? [house.w, house.f] : null), 0, 0);
  const vx0 = V.camX - 48, vx1 = V.camX + V.vw + 48, vy0 = V.camY - 64, vy1 = V.camY + V.vh + 64;
  const vis = (x, y) => x > vx0 && x < vx1 && y > vy0 && y < vy1;
  const L = []; const shadows = [];
  // 밭
  const rain = isRaining(), realRain = weatherOf(dayNow()) === 'rain';
  if (sc === SC.f) {
    const farm = viewedFarm();
    if (farm) for (let j = 0; j < FH; j++) for (let i = 0; i < FW; i++) {
      const v = farm[j * FW + i]; if (!tTill(v)) continue; const px = (FIELD.x + i) * 16, py = (FIELD.y + j) * 16;
      ctx.drawImage(ART.soil[tWet(v) || realRain ? 1 : 0], px, py);
      const c = tCrop(v); if (c >= 0) L.push({ sy: py + 13, spr: ART.crop[c][tStage(v)], x: px - 1, y: py - 18, glow: ripe(v) });
    }
    for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) if (sc.fence[ty * sc.w + tx]) {
      const f = (dx, dy) => inb(sc, tx + dx, ty + dy) && sc.fence[(ty + dy) * sc.w + tx + dx];
      const m = (f(-1, 0) ? 1 : 0) | (f(1, 0) ? 2 : 0) | (f(0, -1) ? 4 : 0) | (f(0, 1) ? 8 : 0);
      L.push({ sy: ty * 16 + 12, spr: fenceSprite(m), x: tx * 16 - 1, y: ty * 16 - 3 });
    }
  }
  // 집 안 가구
  if (house) {
    for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') ctx.drawImage(furnSprite(it.t, it.r), it.x * 16 - 1, (it.y + f.h) * 16 - (f.h * 16 + f.up) - 1); }
    for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer === 'solid') L.push({ sy: (it.y + f.h) * 16 - 2, spr: furnSprite(it.t, it.r), x: it.x * 16 - 1, y: (it.y + f.h) * 16 - (f.h * 16 + f.up) - 1 }); }
  }
  for (const o of sc.objs) if (vis(o.x + 20, o.y + 20)) { L.push(o); if (o.sh) shadows.push(o.sh); }
  if (sc === SC.v) for (const mb of S.mail) L.push({ sy: mb.y * 16 + 13, spr: mailSprite(mb.col), x: mb.x * 16, y: mb.y * 16 + 16 - 27 });
  // 사람
  const people = everyoneHere();
  for (const e of people) if (vis(e.rx, e.ry)) { L.push({ sy: e.ry, who: e }); shadows.push([e.rx, e.ry - 1, 5, 2]); }
  L.push({ sy: S.me.y, who: null }); shadows.push([S.me.x, S.me.y - 1, 5, 2]);
  ctx.fillStyle = PAL.groundShadow;
  for (const [x, y, rx, ry] of shadows) { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); ctx.fill(); }
  L.sort((a, b) => a.sy - b.sy); S.drawn = L.length;
  for (const d of L) {
    if (d.who !== undefined) { drawPerson(d.who, t); continue; }
    ctx.drawImage(d.spr, Math.round(d.x), Math.round(d.y));
    if (d.kind === 'fountain') drawSpray(d, t);
    if (d.glow && Math.floor(t / 500) % 2) { ctx.fillStyle = PAL.sparkle; ctx.fillRect(d.x + 14, d.y + 14, 1, 1); ctx.fillRect(d.x + 3, d.y + 20, 1, 1); }
  }
  // 손에 든 칸 · 꾸미기 그림자
  drawCursor(sc, house, t);
  // 튀는 알갱이
  for (const p of S.fx) { ctx.globalAlpha = clamp(p.life / p.max, 0, 1); ctx.fillStyle = p.col; ctx.fillRect(Math.round(p.x), Math.round(p.y), p.s, p.s); }
  ctx.globalAlpha = 1;
  // 머리 위 감정
  for (const e of [null, ...people]) { const o = e || S.me; if (o.emo && o.emo.until > t) { const x = Math.round((e ? e.rx : S.me.x) - 8), y = Math.round((e ? e.ry : S.me.y) - 46 - Math.sin((o.emo.until - t) / 150) * 1.5); ctx.fillStyle = PAL.bubble; ctx.fillRect(x, y, 16, 15); ctx.fillRect(x + 6, y + 15, 4, 2); ctx.fillStyle = PAL.outline; ctx.fillRect(x, y - 1, 16, 1); ctx.fillRect(x, y + 15, 6, 1); ctx.fillRect(x + 10, y + 15, 6, 1); ctx.fillRect(x - 1, y, 1, 15); ctx.fillRect(x + 16, y, 1, 15); ctx.drawImage(ART.emo[o.emo.k], x - 1, y - 1); } }
  // 화면 좌표로: 빛 · 비 · 이름 · 말풍선
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  drawWeatherLight(sc, house, t, rain);
  drawLabels(people, t);
}
function drawPerson(e, t) {
  const me = !e; const p = me ? null : e.p;
  const x = Math.round(me ? S.me.x : e.rx), y = Math.round(me ? S.me.y : e.ry);
  const lk = me ? S.save.look : p.lk, dir = me ? S.me.dir : p.d;
  const fr = me ? frameOf(S.me) : p.m ? [1, 0, 2, 0][Math.floor(t / 120) % 4] : 0;
  ctx.drawImage(charSprite(lk, dir, fr), x - 9, y - 27);
  const act = me ? S.me.act : e.act;
  if (act && act.until > t) {
    const k = TOOLS[act.k].k; const ic = ART.icon[k]; const sw = Math.sin(((act.until - t) / 260) * Math.PI) * 3;
    ctx.drawImage(ic, x - 6 + FACE_DX[dir] * 0.7, y - 16 + FACE_DY[dir] * 0.35 - sw, 12, 12);
  }
}
function drawSpray(d, t) {
  const cx = d.x + 33, top = d.y + 6;
  for (let k = 0; k < 14; k++) {
    const ph = ((t / 1100) + k / 14) % 1, side = k % 2 ? 1 : -1, sp = 8 + (k % 5) * 3;
    const x = cx + side * ph * sp, y = top + ph * -6 + ph * ph * 22;
    ctx.fillStyle = k % 3 ? PAL.blue25 : PAL.white; ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
  }
}
function drawCursor(sc, house, t) {
  if (house && S.deco.on && S.owner === S.sid) {
    const h = S.hover; if (!h) return;
    const tx = Math.floor(h.x / 16), ty = Math.floor(h.y / 16), hold = S.deco.hold;
    if (hold) {
      const f = FURN_BY[hold.t]; const ok = canPlace(house, hold.t, tx, ty, null, meBox());
      ctx.globalAlpha = 0.75; ctx.drawImage(furnSprite(hold.t, hold.r), tx * 16 - 1, (ty + f.h) * 16 - (f.h * 16 + f.up) - 1); ctx.globalAlpha = 1;
      ctx.strokeStyle = ok ? PAL.placeOk : PAL.placeBad; ctx.lineWidth = 1; ctx.strokeRect(tx * 16 + 0.5, ty * 16 + 0.5, f.w * 16 - 1, f.h * 16 - 1);
    } else { const it = itemAt(house, tx, ty); if (it) { const f = FURN_BY[it.t]; ctx.strokeStyle = PAL.gold; ctx.lineWidth = 1; ctx.strokeRect(it.x * 16 + 0.5, it.y * 16 + 0.5, f.w * 16 - 1, f.h * 16 - 1); } }
    return;
  }
  if (sc === SC.f && S.owner === S.sid) {
    const [tx, ty] = cursorTile(); if (!inField(tx, ty)) return;
    const a = 0.55 + 0.35 * Math.sin(t / 180);
    ctx.strokeStyle = withAlpha(PAL.white, a); ctx.lineWidth = 1; ctx.strokeRect(tx * 16 + 0.5, ty * 16 + 0.5, 15, 15);
  }
}
function isRaining() { return weatherOf(dayNow()) === 'rain'; }
function lightsNow(sc, house) {
  const out = sc.lights.slice();
  if (house) for (const it of house.items) if (FURN_BY[it.t].light) out.push([it.x * 16 + 8, it.y * 16 + 2, 44]);
  out.push([S.me.x, S.me.y - 12, sc.indoor ? 26 : 30]);
  return out;
}
function drawWeatherLight(sc, house, t, rain) {
  const hr = gameHour(); let dark = darknessAt(hr);
  if (sc.indoor) dark *= 0.55;
  if (!sc.indoor && hr > 16.5 && hr < 19.5) { const k = 1 - Math.abs(hr - 18) / 1.5; ctx.fillStyle = withAlpha(PAL.dusk, 0.13 * k); ctx.fillRect(0, 0, V.cw, V.ch); }
  if (rain && !sc.indoor) { ctx.fillStyle = PAL.rainVeil; ctx.fillRect(0, 0, V.cw, V.ch); }
  if (dark > 0.01) {
    const w = LC.width, h = LC.height;
    lx.globalCompositeOperation = 'source-over'; lx.clearRect(0, 0, w, h);
    lx.fillStyle = withAlpha(PAL.night, dark); lx.fillRect(0, 0, w, h);
    lx.globalCompositeOperation = 'destination-out';
    for (const [wx, wy, r] of lightsNow(sc, house)) {
      const [sx, sy] = toScreen(wx, wy); const qx = sx / 4, qy = sy / 4, rr = (r * V.S / 4) * (1 + 0.04 * Math.sin(t / 260 + wx));
      if (qx < -rr || qy < -rr || qx > w + rr || qy > h + rr) continue;
      const g = lx.createRadialGradient(qx, qy, 0, qx, qy, rr); g.addColorStop(0, PAL.maskFull); g.addColorStop(0.55, PAL.maskSoft); g.addColorStop(1, PAL.maskNone);
      lx.fillStyle = g; lx.fillRect(qx - rr, qy - rr, rr * 2, rr * 2);
    }
    lx.globalCompositeOperation = 'source-over';
    ctx.imageSmoothingEnabled = true; ctx.drawImage(LC, 0, 0, V.cw, V.ch); ctx.imageSmoothingEnabled = false;
    ctx.globalCompositeOperation = 'lighter';
    for (const [wx, wy, r] of lightsNow(sc, house)) {
      const [sx, sy] = toScreen(wx, wy); const rr = r * V.S * 0.55; if (sx < -rr || sy < -rr || sx > V.cw + rr || sy > V.ch + rr) continue;
      const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, rr); g.addColorStop(0, withAlpha(PAL.lampLight, 0.22 * dark)); g.addColorStop(1, withAlpha(PAL.lampLight, 0));
      ctx.fillStyle = g; ctx.fillRect(sx - rr, sy - rr, rr * 2, rr * 2);
    }
    ctx.globalCompositeOperation = 'source-over';
  }
  if (rain && !sc.indoor && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    ctx.strokeStyle = PAL.rainStreak; ctx.lineWidth = Math.max(1, V.dpr); ctx.beginPath();
    const n = Math.floor((V.cw * V.ch) / 9000), L2 = 9 * V.dpr;
    for (let i = 0; i < n; i++) { const sp = 0.55 + ((i * 37) % 10) / 20; const x = (i * 193.7 + t * 0.06 * sp) % (V.cw + 40) - 20; const y = (i * 91.3 + t * 0.6 * sp) % (V.ch + 20) - 10; ctx.moveTo(x, y); ctx.lineTo(x - 2 * V.dpr, y + L2); }
    ctx.stroke();
  }
}
function wrapText(text, maxW) {
  const out = []; let line = '', over = false;
  const push = (l) => { if (out.length < 3) out.push(l); else over = true; };
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const nl = line ? line + ' ' + word : word;
    if (ctx.measureText(nl).width <= maxW) { line = nl; continue; }
    if (line) { push(line); line = ''; }
    if (ctx.measureText(word).width <= maxW) { line = word; continue; }
    for (const ch of word) { const n2 = line + ch; if (ctx.measureText(n2).width > maxW && line) { push(line); line = ch; } else line = n2; }
  }
  if (line) push(line);
  if (over) out[2] = out[2].slice(0, -1) + '…';
  return out;
}
function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
function drawLabels(people, t) {
  const d = V.dpr; const near = (x, y, r) => Math.hypot(x - S.me.x, y - S.me.y) < r;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  // 이름표
  ctx.font = `700 ${13 * d}px ${FONT}`;
  const tag = (name, wx, wy, col, dim) => {
    const [sx0, sy0] = toScreen(wx, wy); const w = ctx.measureText(name).width + 10 * d, h = 18 * d;
    // 화면 가장자리에 걸친 것만 안으로 당긴다 — 멀리 화면 밖에 있는 사람 이름은 그리지 않는다
    if (sx0 < -w / 2 || sx0 > V.cw + w / 2 || sy0 < -40 * V.S || sy0 > V.ch + h) return;
    const sx = clamp(sx0, w / 2 + 4 * d, V.cw - w / 2 - 4 * d), sy = clamp(sy0, h / 2 + 4 * d, V.ch - h / 2 - 4 * d);
    ctx.globalAlpha = dim ? 0.8 : 1; ctx.fillStyle = PAL.tagBack; rrect(sx - w / 2, sy - h / 2, w, h, 6 * d); ctx.fill();
    ctx.fillStyle = col; ctx.fillText(name, sx, sy + d); ctx.globalAlpha = 1;
  };
  for (const e of people) tag(nameOf(e), e.rx, e.ry - 33, PAL.nameTag, false);
  tag(myName(), S.me.x, S.me.y - 33, PAL.gold, false);
  if (S.scene === SC.v) for (const mb of S.mail) if (near(mb.x * 16 + 8, mb.y * 16, 16 * 3.2)) tag(mb.label, mb.x * 16 + 8, mb.y * 16 - 8, PAL.inkLight, false);
  // 가까운 것 안내
  const a = nearestAct(); if (a) { const [cx, cy] = a.pt; tag(a.label + ' · Space', cx, cy, PAL.white, false); }
  // 말풍선
  ctx.font = `${15 * d}px ${FONT}`;
  const bub = (o, wx, wy) => {
    if (!o.bubble || o.bubble.until < t) return;
    const lines = wrapText(o.bubble.m, 170 * d); const lh = 19 * d; let w = 0; for (const l of lines) w = Math.max(w, ctx.measureText(l).width);
    w += 18 * d; const h = lines.length * lh + 12 * d; const [sx1, sy0] = toScreen(wx, wy);
    if (sx1 < -w / 2 || sx1 > V.cw + w / 2 || sy0 < -44 * V.S || sy0 > V.ch + h) return; // 화면 밖 사람의 말풍선은 그리지 않는다(대화창에는 남음)
    const sx = clamp(sx1, w / 2 + 4 * d, V.cw - w / 2 - 4 * d);
    // 위가 모자라면 발밑에 꼬리 없이 — 머리와 이름표를 가리지 않게
    const below = sy0 - h < 4 * d, sy = below ? sy0 + 52 * V.S : sy0 - h;
    const fade = clamp((o.bubble.until - t) / 400, 0, 1); ctx.globalAlpha = fade;
    ctx.fillStyle = PAL.bubble; ctx.strokeStyle = PAL.outline; ctx.lineWidth = 2 * d; rrect(sx - w / 2, sy, w, h, 9 * d); ctx.fill(); ctx.stroke();
    if (!below) {
      ctx.beginPath(); ctx.moveTo(sx - 6 * d, sy + h - 1); ctx.lineTo(sx, sy + h + 8 * d); ctx.lineTo(sx + 6 * d, sy + h - 1); ctx.fill(); ctx.stroke();
      ctx.fillStyle = PAL.bubble; ctx.fillRect(sx - 5 * d, sy + h - 3 * d, 10 * d, 3 * d);
    }
    ctx.fillStyle = PAL.outline; lines.forEach((l, i) => ctx.fillText(l, sx, sy + 6 * d + lh * i + lh / 2 + d));
    ctx.globalAlpha = 1;
  };
  for (const e of people) bub(e, e.rx, e.ry - 44);
  bub(S.me, S.me.x, S.me.y - 44);
  // 떠오르는 글
  ctx.font = `700 ${16 * d}px ${FONT}`;
  for (const f of S.floats) { const k = (t - f.t0) / 1300; if (k > 1) continue; const [sx, sy] = toScreen(f.x, f.y - k * 18); ctx.globalAlpha = 1 - k * k; ctx.fillStyle = PAL.outline; ctx.fillText(f.text, sx + d, sy + d); ctx.fillStyle = f.col; ctx.fillText(f.text, sx, sy); }
  ctx.globalAlpha = 1;
}
function burst(x, y, col, n, up) { for (let i = 0; i < n; i++) S.fx.push({ x: x + (rand() - 0.5) * 8, y: y + (rand() - 0.5) * 4, vx: (rand() - 0.5) * 50, vy: -rand() * (up ? 70 : 40) - 10, g: 160, life: 0.5 + rand() * 0.4, max: 0.9, col, s: rand() < 0.3 ? 2 : 1 }); }
function float(x, y, text, col) { S.floats.push({ x, y, text, col: col || PAL.gold, t0: performance.now() }); }
function stepFx(dt) {
  for (const p of S.fx) { p.vy += p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.life -= dt; }
  S.fx = S.fx.filter((p) => p.life > 0); const t = performance.now(); S.floats = S.floats.filter((f) => t - f.t0 < 1300);
}

// ---- 화면 둘레: 머리 띠 · 알림 · 대화 · 도구 · 창 ------------------------------------
const UI = {};
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function btn(text, cls, on) { const b = el('button', 'btn' + (cls ? ' ' + cls : ''), text); b.type = 'button'; if (on) b.onclick = on; return b; }
// 도트 그림을 DOM 에 붙일 때는 새 캔버스에 옮겨 그리고 정수 배로 키운다.
function thumb(spr, box) {
  const c = document.createElement('canvas'); c.width = spr.width; c.height = spr.height; c.getContext('2d').drawImage(spr, 0, 0);
  let k = Math.min(box / spr.width, box / spr.height); if (k >= 1) k = Math.floor(k);
  c.style.width = Math.round(spr.width * k) + 'px'; c.style.height = Math.round(spr.height * k) + 'px'; c.style.imageRendering = 'pixelated';
  return c;
}
UI.toast = (m) => {
  const box = $('#toasts'); const t = el('div', 'toast', m); box.append(t);
  const max = matchMedia('(max-width:700px)').matches ? 2 : 3; // 좁은 화면에서는 둘까지 — 시계 · 장소 판을 오래 가리지 않게
  while (box.children.length > max) box.firstChild.remove();
  setTimeout(() => t.remove(), 2800);
};
function addLog(p) { const L = $('#log'); L.append(p); while (L.children.length > 40) L.firstChild.remove(); L.scrollTop = L.scrollHeight; }
// 화면 읽기 프로그램에는 남의 말을 읽어 준다(내 말은 대화창에만)
UI.log = (name, m, where, announce) => {
  const p = el('p'); p.append(el('b', null, name), document.createTextNode(m)); if (where) p.append(el('i', null, where)); addLog(p);
  S.talk.push({ name, m, t: Date.now() }); if (S.talk.length > 12) S.talk.shift();
  if (announce) $('#sayLive').textContent = name + ': ' + m;
};
UI.sys = (m) => { addLog(el('p', 'sys', m)); $('#sayLive').textContent = m; };
// 연결 표지는 부모 화면의 표지 값(status)을 작게 옮긴다
// 낱말은 부모 화면 가운데 판과 같다(한 상태 한 글)
const NET_WORDS = { live: '실시간', slow: '느린 연결', retry: '다시 붙는 중', moved: '다른 창에서 들어왔어요', full: '마을이 꽉 찼어요', off: '꺼짐' };
UI.net = () => {
  const st = bridgeCall(() => String(BRIDGE.status()), '');
  const known = Object.prototype.hasOwnProperty.call(NET_WORDS, st);
  const key = known ? st : NET.connected ? 'live' : 'wait', word = known ? NET_WORDS[st] : NET.connected ? '연결됨' : '연결 중';
  const n = $('#net'); if (n.dataset.st !== key) n.dataset.st = key;
  const t = $('#netTxt'); if (t.textContent !== word) t.textContent = word;
};
UI.people = () => { S.peopleDirty = true; };
function realPeers() { return [...NET.peers.values()].filter((e) => e.p); }
function peopleSig() {
  const r = realPeers().map((e) => e.peer + '|' + nameOf(e) + '|' + e.p.sc + '|' + e.sid + (e.farm ? 1 : 0)).join('#');
  return r + '#' + S.sceneKey + '#' + myName() + '#' + S.sidNum;
}
UI.peopleTick = () => {
  if (!S.peopleDirty) return; S.peopleDirty = false;
  const sig = peopleSig(); if (sig === S.peopleSig) return; S.peopleSig = sig;
  refreshMail();
  $('#nPeople').textContent = String(1 + realPeers().length);
  if (!$('#side').hidden) renderWho();
};
function whoRow(list, col, name, at, button) {
  const d = el('span', 'dot'); d.style.background = col; const nm = el('span', 'nm', name); nm.append(el('span', 'at', at));
  list.append(d, nm, button || el('span'));
}
function renderWho() {
  const L = $('#whoList'); L.textContent = '';
  whoRow(L, lookShirt(S.save.look), myName() + ' · 나', sceneLabelOf(S.sceneKey), btn('내 모습', 'ghost', () => UI.avatar()));
  for (const e of realPeers()) whoRow(L, lookShirt(e.p.lk), nameOf(e), sceneLabelOf(e.p.sc), btn('찾아가기', '', () => goToPeer(e)));
}
UI.hotbar = () => {
  const hb = $('#hotbar'); hb.textContent = '';
  TOOLS.forEach((t, i) => {
    const b = el('button', 'slot' + (S.tool === i ? ' on' : '')); b.type = 'button'; b.title = t.n + ' (' + (i + 1) + ')';
    const cnt = t.seed != null ? S.save.seeds[t.seed] : null;
    b.setAttribute('aria-label', t.n + (cnt != null ? ' ' + cnt + '개' : '')); b.setAttribute('aria-pressed', String(S.tool === i));
    b.append(thumb(ART.icon[t.k], 36), el('span', 'k', String(i + 1))); if (cnt != null) b.append(el('span', 'n', String(cnt)));
    b.onclick = () => { setTool(i); cv.focus(); };
    hb.append(b);
  });
};
UI.emotes = () => {
  const box = $('#emos'); box.textContent = '';
  for (const e of EMOTES) { const b = el('button'); b.type = 'button'; b.title = e.n; b.setAttribute('aria-label', e.n); b.append(thumb(ART.emo[e.k], 28)); b.onclick = () => { emote(e.k); cv.focus(); }; box.append(b); }
};
UI.hud = () => {
  const d = dayNow(); $('#hClock').textContent = clockText();
  $('#hDay').textContent = dayLabel(d) + '일 · ' + WEATHER_KO[weatherOf(d)];
  $('#hCoin').textContent = S.save.coins.toLocaleString('ko-KR') + '원';
};
UI.where = () => { const visit = S.owner && S.owner !== S.sid; $('#hWhere').textContent = sceneLabelOf(S.sceneKey) + (visit ? ' · 구경 중' : ''); };
// 꾸미기 판은 꾸미는 동안만 펼친다 — 평소에는 「집 꾸미기」 단추 하나라 방을 가리지 않는다
UI.deco = () => {
  const mine = S.scene === SC.h && S.owner === S.sid, d = $('#deco'); d.hidden = !mine;
  const on = mine && S.deco.on; d.classList.toggle('open', on); $('#stage').classList.toggle('decoOpen', on); $('#decoBody').hidden = !on; $('#bTurn').hidden = !on; $('#bStow').hidden = !on;
  if (!on) { if (mine) { const bd = $('#bDeco'); bd.classList.remove('on'); bd.setAttribute('aria-pressed', 'false'); bd.textContent = '집 꾸미기'; } measureInsets(); return; }
  const h = S.save.house, hold = S.deco.hold;
  const bd = $('#bDeco'); bd.classList.add('on'); bd.setAttribute('aria-pressed', 'true'); bd.textContent = '꾸미기 끝';
  $('#bStow').disabled = !hold; $('#bTurn').disabled = !hold;
  const fl = $('#furnList'); fl.textContent = '';
  const ids = FURN.filter((f) => S.save.inv[f.id] || (hold && hold.t === f.id));
  for (const f of ids) {
    const b = el('button', 'fi' + (hold && hold.t === f.id ? ' on' : '')); b.type = 'button';
    b.append(thumb(furnSprite(f.id, 0), 34), el('span', null, f.n), el('span', 'n', String(S.save.inv[f.id] || 0)));
    b.onclick = () => takeFromInv(f.id);
    fl.append(b);
  }
  if (!ids.length) fl.append(el('p', 'note', '창고가 비었어요 — 마을 가게에서 가구를 사요'));
  const sw = (box, arr, cur, set) => { box.textContent = ''; arr.forEach((a, i) => { const b = el('button', i === cur ? 'on' : ''); b.type = 'button'; b.style.background = a.c; b.title = a.n; b.setAttribute('aria-label', a.n); b.setAttribute('aria-pressed', String(i === cur)); b.onclick = () => { set(i); houseChanged(); UI.deco(); }; box.append(b); }); };
  sw($('#wallSw'), WALLS, h.w, (i) => (h.w = i)); sw($('#floorSw'), FLOORS, h.f, (i) => (h.f = i));
  $('#decoHint').textContent = hold ? FURN_BY[hold.t].n + ' 들고 있어요 — 방바닥을 누르면 놓여요 · R 방향 · Del 창고 · Esc 취소' : '가구를 고르고 방바닥을 누르면 놓여요. 놓인 가구를 누르면 다시 집어요. 가구는 ' + HOUSE_MAX + '개까지 둘 수 있어요.';
  measureInsets();
};
// 사람들 판 열고 닫기
function toggleSide() {
  const side = $('#side'), open = side.hidden; side.hidden = !open;
  $('#bPeople').classList.toggle('on', open); $('#bPeople').setAttribute('aria-pressed', String(open));
  if (open) { S.peopleSig = ''; S.peopleDirty = true; UI.peopleTick(); renderWho(); }
}

// ---- 창 ---------------------------------------------------------------------
UI.modalOpen = () => $('#modal').classList.contains('on');
UI.open = (title, build) => {
  if (!UI.modalOpen()) S.modalRet = document.activeElement;
  // 터치 · 펜으로 방금 누른 것이 창을 열었을 때만 잠깐 click 을 버린다(마우스 click 은 창에 떨어지지 않는다)
  S.modalT = S.ptrType && S.ptrType !== 'mouse' && performance.now() - (S.ptrT || 0) < 150 ? performance.now() : 0;
  const card = $('#card'); card.textContent = '';
  card.append(btn('닫기', 'ghost x', UI.close), el('h2', null, title)); build(card);
  $('#modal').classList.add('on'); card.setAttribute('aria-label', title); setInert(true);
  // 첫 초점은 닫기 단추 — 입력 칸에 주면 터치 화면에서 자판이 바로 올라온다
  const first = card.querySelector('.x'); if (first) first.focus({ preventScroll: true });
  keys.clear(); S.me.path = null;
};
// 닫으면 연 단추로 초점을 돌려준다(없으면 게임 화면)
// 창이 열린 동안 뒤의 단추들은 누를 수도 Tab 으로 갈 수도 없게
function setInert(on) { for (const q of ['header.top', '.bottom', '#side', '#deco', '#cv']) { const e = $(q); if (e) e.inert = on; } }
UI.close = () => { $('#modal').classList.remove('on'); setInert(false); const r = S.modalRet; S.modalRet = null; (r && r.isConnected && r !== document.body && !r.closest('#modal') ? r : cv).focus({ preventScroll: true }); };
// 창이 열려 있는 동안 Tab 은 창 안에서만 돈다
UI.trapTab = (ev) => {
  const card = $('#card'); const list = [...card.querySelectorAll('button:not([disabled]),input,[tabindex]:not([tabindex="-1"])')].filter((x) => x.offsetParent);
  if (!list.length) return; const first = list[0], last = list[list.length - 1], a = document.activeElement;
  if (!card.contains(a)) { ev.preventDefault(); first.focus(); }
  else if (ev.shiftKey && a === first) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && a === last) { ev.preventDefault(); first.focus(); }
};
function coinLine(card) { const p = el('p', 'mark', ''); const upd = () => (p.textContent = '가진 돈 ' + S.save.coins.toLocaleString('ko-KR') + '원'); upd(); card.append(p); return upd; }
UI.shop = () => UI.open('씨앗 · 가구 가게', (card) => {
  const upd = coinLine(card); const refreshers = [];
  card.append(el('h3', null, '씨앗'));
  const g1 = el('div', 'goods'); card.append(g1);
  CROPS.forEach((c, ci) => {
    const g = el('div', 'good'); const info = el('div'); const have = el('span');
    info.append(el('b', null, c.n + ' 씨앗'), el('span', null, c.seed + '원 · ' + c.days + '일 · 팔면 ' + c.sell + '원' + (c.regrow ? ' · 다시 열림' : '')), el('br'), have);
    const b = btn('사기', '', () => { if (S.save.coins < c.seed) return UI.toast('돈이 모자라요'); S.save.coins -= c.seed; S.save.seeds[ci]++; markDirty(); UI.hotbar(); all(); });
    const r = () => { have.textContent = '가진 것 ' + S.save.seeds[ci] + '개'; b.disabled = S.save.coins < c.seed; }; refreshers.push(r);
    g.append(thumb(ART.icon['seed' + ci], 40), info, b); g1.append(g);
  });
  card.append(el('h3', null, '가구'));
  const g2 = el('div', 'goods'); card.append(g2);
  for (const f of FURN) {
    const g = el('div', 'good'); const info = el('div'); const have = el('span');
    info.append(el('b', null, f.n), el('span', null, f.price + '원 · ' + f.w + '×' + f.h + '칸' + (f.layer === 'wall' ? ' · 벽' : f.layer === 'floor' ? ' · 바닥' : '')), el('br'), have);
    const b = btn('사기', '', () => { if (S.save.coins < f.price) return UI.toast('돈이 모자라요'); S.save.coins -= f.price; S.save.inv[f.id] = (S.save.inv[f.id] || 0) + 1; markDirty(); UI.toast(f.n + ' 샀어요 — 집 창고에 들어갔어요'); all(); });
    const r = () => { const placed = S.save.house.items.filter((it) => it.t === f.id).length; have.textContent = '창고 ' + (S.save.inv[f.id] || 0) + ' · 집에 ' + placed; b.disabled = S.save.coins < f.price; }; refreshers.push(r);
    g.append(thumb(furnSprite(f.id, 0), 40), info, b); g2.append(g);
  }
  function all() { upd(); refreshers.forEach((r) => r()); }
  all();
});
UI.bin = () => UI.open('출하 상자', (card) => {
  const upd = coinLine(card); const box = el('div'); card.append(box);
  const redraw = () => {
    box.textContent = ''; let total = 0;
    const g = el('div', 'goods');
    CROPS.forEach((c, ci) => { const n = S.save.crops[ci]; total += n * c.sell; const it = el('div', 'good'); const info = el('div'); info.append(el('b', null, c.n + ' ' + n + '개'), el('span', null, '하나에 ' + c.sell + '원')); it.append(thumb(ART.crop[ci][c.days], 40), info); g.append(it); });
    box.append(g);
    const sell = btn(total ? '모두 팔기 · ' + total.toLocaleString('ko-KR') + '원' : '팔 것이 없어요', '', () => {
      S.save.coins += total; S.save.crops = [0, 0, 0]; markDirty(); float(S.me.x, S.me.y - 30, '+' + total + '원'); burst(S.me.x, S.me.y - 20, PAL.gold, 14, true); UI.toast(total.toLocaleString('ko-KR') + '원 벌었어요'); upd(); redraw(); UI.hud();
    });
    sell.disabled = !total; sell.style.marginTop = '10px'; box.append(sell);
  };
  redraw();
});
UI.board = () => UI.open('마을 게시판', (card) => {
  card.append(el('h3', null, '날씨'));
  const w = el('div', 'board'); const d0 = dayNow();
  for (let k = 0; k < 4; k++) { const d = d0 + k; w.append(el('p', null, (k === 0 ? '오늘' : k === 1 ? '내일' : k + '일 뒤') + ' · ' + dayLabel(d) + '일 · ' + WEATHER_KO[weatherOf(d)])); }
  card.append(w, el('h3', null, '최근 이야기'));
  const t = el('div', 'board');
  if (!S.talk.length) t.append(el('p', null, '아직 아무 말도 없어요'));
  for (const m of S.talk.slice().reverse()) { const p = el('p'); p.append(el('b', null, m.name + '  '), document.createTextNode(m.m)); t.append(p); }
  card.append(t, el('p', 'mark', '최근 이야기는 이 화면을 연 뒤에 오간 말만 보여요. 어디에도 남지 않아요.'));
});
UI.avatar = () => UI.open('내 모습', (card) => {
  const look = S.save.look.split('').map(Number); let dir = 0, fr = 0;
  const wrap = el('div', 'av'); const pv = document.createElement('canvas'); pv.width = 30; pv.height = 45; const px = pv.getContext('2d'); px.imageSmoothingEnabled = false;
  const right = el('div'); wrap.append(pv, right); card.append(wrap);
  const drawPv = () => { px.clearRect(0, 0, 30, 45); px.fillStyle = PAL.blackA13; px.beginPath(); px.ellipse(15, 37, 6, 2, 0, 0, Math.PI * 2); px.fill(); px.drawImage(charSprite(look.join(''), dir, fr), 6, 9); };
  const id = el('p', 'field'); id.append(el('span', null, '아이디 '), el('b', null, myName())); right.append(id);
  const rows = [['피부', SKIN.map((c) => ({ c }))], ['머리 모양', HAIRS.map((n) => ({ n }))], ['머리 색', HAIRC.map((c) => ({ c }))], ['윗옷', SHIRT.map((c) => ({ c }))], ['바지', PANTS.map((c) => ({ c }))]];
  const pickers = [];
  rows.forEach(([name, opts], ri2) => {
    right.append(el('h3', null, name)); const box = el('div', 'pick'); right.append(box);
    const paint = () => { box.textContent = ''; opts.forEach((o, i) => { const b = el('button', look[ri2] === i ? 'on' : '', o.n ? o.n[0] : ''); b.type = 'button'; b.title = o.n || name + ' ' + (i + 1); b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', String(look[ri2] === i)); b.style.background = o.c || PAL.slot; b.onclick = () => { look[ri2] = i; paint(); drawPv(); }; box.append(b); }); };
    pickers.push(paint); paint();
  });
  const DIRS = [0, 3, 1, 2];
  const row = el('div', 'row'); row.style.marginTop = '14px';
  row.append(btn('돌려 보기', 'ghost', () => { dir = DIRS[(DIRS.indexOf(dir) + 1) % 4]; drawPv(); }),
    btn('아무렇게나', 'ghost', () => { randomLook().split('').forEach((v, i) => (look[i] = +v)); pickers.forEach((d) => d()); drawPv(); }),
    btn('이대로 하기', 'on', () => { S.save.look = look.join(''); markDirty(); S.peopleDirty = true; netTick(); UI.close(); UI.toast('모습을 바꿨어요'); }));
  card.append(row);
  drawPv(); let n = 0; const iv = setInterval(() => { if (!UI.modalOpen() || !pv.isConnected) return clearInterval(iv); fr = [1, 0, 2, 0][n++ % 4]; drawPv(); }, 180);
});
UI.help = () => UI.open('도움말', (card) => {
  const k = el('div', 'keys');
  [['방향키 · WASD', '걷기'], ['화면 누르기', '그 자리로 걸어가기 · 가까우면 바로 쓰기'], ['Space · E', '앞에 있는 것 쓰기(밭 · 가게 · 게시판 · 우편함 · 출하 상자)'], ['1 ~ 6', '도구 고르기'], ['Enter', '말하기(말풍선 · 대화창)'], ['R · Del · Esc', '집 꾸미기: 방향 바꾸기 · 창고에 넣기 · 취소']]
    .forEach(([a, b]) => { const kb = el('kbd', null, a); k.append(kb, el('span', null, b)); });
  card.append(el('h3', null, '조작'), k);
  card.append(el('h3', null, '마을'));
  for (const s of ['마을에 들어온 사람끼리 위치 · 말 · 감정 표현이 바로 오가요. 우편함이나 「찾아가기」로 이웃의 농장과 집을 구경할 수 있어요.',
    store.ok ? '말은 어디에도 남지 않아요. 내 농장 · 집 · 돈은 이 브라우저에만 남아요.' : '말은 어디에도 남지 않아요. 이 브라우저에서는 농장 · 집 · 돈도 저장이 안 돼서 화면을 닫으면 처음부터 다시 시작해요.'])
    card.append(el('p', null, s));
  card.append(el('h3', null, '하루'));
  card.append(el('p', null, '하루는 실제 5분이에요(06:00 ~ 02:00). 물 준 날이나 비 온 날 지나면 작물이 한 단계 자라요. 모든 사람이 같은 시계 · 같은 날씨를 봐요.'));
});
UI.init = () => {
  $('#bPeople').onclick = () => toggleSide();
  $('#bMe').onclick = () => UI.avatar();
  // 아이디는 커뮤니티 화면의 아이디 폼이 바꾼다
  $('#bRename').onclick = () => bridgeCall(() => BRIDGE.rename());
  $('#bHelp').onclick = () => UI.help();
  // 바깥을 눌러 닫기는 click 에서 — pointerdown 이면 그 뒤 브라우저가 초점을 body 로 옮겨 버린다
  // 터치로 연 창은 손가락을 뗄 때 오는 click 이 창 위에 떨어진다 — 연 직후 잠깐은 그 click 을 버린다(바로 닫힘 · 단추 눌림 막기)
  $('#modal').addEventListener('click', (ev) => { if (S.modalT && performance.now() - S.modalT < 450) { ev.stopImmediatePropagation(); ev.preventDefault(); } }, true);
  $('#modal').addEventListener('click', (ev) => { if (ev.target === $('#modal')) UI.close(); });
  $('#bDeco').onclick = () => setDeco(!S.deco.on);
  $('#bStow').onclick = () => stow();
  $('#bTurn').onclick = () => { if (S.deco.hold) S.deco.hold.r ^= 1; };
  const inp = $('#sayIn');
  inp.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); inp.blur(); cv.focus(); return; }
    if (ev.key !== 'Enter') return; ev.preventDefault(); if (ev.isComposing || ev.keyCode === 229) return; sendSay();
  });
  $('#sayForm').addEventListener('submit', (ev) => { ev.preventDefault(); sendSay(); });
  UI.hotbar(); UI.emotes(); UI.net(); UI.hud();
};
function sendSay() {
  const inp = $('#sayIn'); const m = cleanText(inp.value, SAY_MAX).trim();
  // 너무 빨리 말하면 글을 그대로 둔다(허브가 받지 않는다)
  if (m && !say(m)) return;
  inp.value = ''; inp.blur(); cv.focus();
}

// ---- 게임 흐름: 저장 · 장면 옮기기 · 조작 · 농사 · 꾸미기 · 돌림 --------------------------
// 저장은 이 브라우저에 사람별 열쇠로(앞사람의 농장이 뜨지 않게). 열쇠는 부모가 신원에서 지은 saveKey.
// 같은 사람의 창 둘은 한 열쇠를 함께 쓴다 — 쓸 때마다 gen 을 늘리고(nextGen), 다른 창에서 들어와 밀린 창(표지 moved)은 쓰지 않는다.
// 쓰기 전에 저장된 gen 이 내가 마지막으로 읽거나 쓴 것보다 크면 그사이 다른 창이 쓴 것이다 — 덮지 않고 그 판을 불러온다(잠든 옛 창이 깨어나도).
// 옛 판 게임은 gen 을 모르는 칸이라 지우고 쓴다 — 없으면 0 으로 쳐서 그 판은 불러오지 않는다. 0 을 쥔 창은 다음 쓰기에서 gen 을 시계에서
// 다시 세므로, 그 앞 gen 을 쥔 낡은 창이 그 뒤의 판을 덮지 않는다
const SAVE_PREFIX = 'tbm.save.v1:';
const SAVE_KEY_RE = /^[A-Za-z0-9_-]{8,64}$/;
const store = {
  ok: true,
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { store.ok = false; /* 저장 못 해도 판은 돈다 */ } },
};
S.talk = []; S.peopleDirty = true; S.peopleSig = ''; S.saveGen = 0;
const genOf = (r) => (r && typeof r === 'object' && r.v === 1 && Number.isSafeInteger(r.gen) && r.gen >= 0 ? r.gen : 0);
// 다음에 쓸 gen — 쥔 gen 이 있으면 하나 늘린다. 0(처음 · 옛 판 탭이 지운 판을 읽음)이면 시계 ms 에서 다시 센다 — 0 부터 세면 앞 gen 을 쥔
// 낡은 창이 더 새 판을 덮는다. 같은 브라우저의 창끼리는 시계가 같고, 2초 저장으로 하나씩 느는 수는 시계보다 한참 느리다
const nextGen = (gen, now) => (gen > 0 ? gen + 1 : Number.isFinite(now) ? Math.max(1, Math.floor(now)) : 1);
function loadSave() {
  let raw = null;
  if (S.saveKey) { try { raw = JSON.parse(store.get(SAVE_PREFIX + S.saveKey) || 'null'); } catch { raw = null; } }
  S.save = fixSave(raw); S.saveGen = genOf(raw);
  return !raw;
}
// 지금 저장소에 든 판 — 없거나 못 읽거나 v1 이 아니면 null(그때는 불러오지 않고 내 판을 쓴다)
function storedSave() {
  try { const r = JSON.parse(store.get(SAVE_PREFIX + S.saveKey) || 'null'); return r && typeof r === 'object' && r.v === 1 ? r : null; } catch { return null; }
}
const movedAway = () => bridgeCall(() => String(BRIDGE.status()), '') === 'moved';
// 들고 있는 가구는 저장할 때 제자리(또는 창고)에 있는 것으로 친다 — 화면을 닫아도 잃지 않게
function saveView() {
  const h = S.deco.hold; if (!h) return S.save;
  const c = JSON.parse(JSON.stringify(S.save));
  if (h.from === 'room') c.house.items.push(h.orig); else c.inv[h.t] = (c.inv[h.t] || 0) + 1;
  return c;
}
// 2초 저장 · 숨음 · pagehide 가 모두 여기로 온다. 밀린 창은 쓰지 않고 손댄 표시를 남긴다(다시 들어오면 그때 쓴다 — 그사이 다른 창이 썼으면
// gen 비교가 막는다)
function writeSave() {
  if (!S.saveKey || !store.ok) { S.dirty = false; return; }
  if (movedAway()) return;
  const cur = storedSave();
  if (genOf(cur) > S.saveGen) { takeSave(cur, true); return; }
  const gen = nextGen(S.saveGen, Date.now());
  store.set(SAVE_PREFIX + S.saveKey, JSON.stringify(Object.assign({}, saveView(), { gen })));
  if (store.ok) S.saveGen = gen;
  S.dirty = false;
}
// 다른 창이 쓴 판으로 바꾼다. 들고 있던 가구는 손만 놓는다 — 불러온 판이 그 가구를 제자리 · 창고에 이미 셌다(cancelHold 는 한 번 더 넣는다).
// 열린 창은 닫는다(창이 쥔 옛 값으로 다시 쓰지 않게). 표시 · 부호 · 부딪힘만 다시 짓고 손댄 표시는 남기지 않는다 — 두 창이 다시 읽고 쓰기를 주고받지 않게
function takeSave(raw, note) {
  S.save = fixSave(raw); S.saveGen = genOf(raw); S.dirty = false; S.deco.hold = null;
  S.farmEnc = encFarm(S.save.farm.t); S.houseEnc = encHouse(S.save.house);
  if (S.scene === SC.h && S.owner === S.sid) { S.houseSolid = houseSolid(S.save.house); unstick(); }
  if (UI.modalOpen()) UI.close();
  UI.hud(); UI.hotbar(); UI.deco(); refreshMail(); S.peopleSig = ''; S.peopleDirty = true;
  if (note) UI.toast('다른 창에서 바뀐 것을 불러왔어요');
}
// 다른 창이 쓴 더 새 판(gen 큼)을 불러온다 — storage 사건 · 다시 보일 때. 손대지 않은 동안만, 밀린 창은 손댄 채여도(어차피 쓰지 않고, 날 넘김이
// 날마다 손댄다 — 막으면 낡은 판을 쥔 채 다시 들어와 이웃에게 먼저 보낸다). 밀린 창에서는 알림 없이
function pullSave() {
  if (!S.saveKey || !store.ok) return;
  const moved = movedAway(), cur = storedSave();
  if ((!S.dirty || moved) && genOf(cur) > S.saveGen) takeSave(cur, !moved);
}
function watchSave() {
  addEventListener('storage', (ev) => { if (S.saveKey && ev.key === SAVE_PREFIX + S.saveKey && ev.newValue != null) pullSave(); });
}
function markDirty() { S.dirty = true; }
function farmChanged() { S.farmEnc = encFarm(S.save.farm.t); markDirty(); }
function houseChanged() { S.houseEnc = encHouse(S.save.house); if (S.scene === SC.h && S.owner === S.sid) { S.houseSolid = houseSolid(S.save.house); unstick(); } markDirty(); }

// ---- 장면 옮기기 -------------------------------------------------------------
const DIRV = [[0, 1], [0, -1], [-1, 0], [1, 0]];
const meTile = () => [Math.floor(S.me.x / 16), Math.floor((S.me.y - 4) / 16)];
const inField = (tx, ty) => tx >= FIELD.x && ty >= FIELD.y && tx < FIELD.x + FIELD.w && ty < FIELD.y + FIELD.h;
const reachTile = (tx, ty) => { const [mx, my] = meTile(); return Math.max(Math.abs(tx - mx), Math.abs(ty - my)) <= 1; };
const onExit = (sc, x, y) => sc.exits.find((e) => x >= e.x && y >= e.y && x < e.x + e.w && y < e.y + e.h);
function freeNear(sc, tx, ty) {
  const seen = new Set(); const q = [[clamp(tx, 0, sc.w - 1), clamp(ty, 0, sc.h - 1)]];
  while (q.length) {
    const [x, y] = q.shift(); const k = y * sc.w + x; if (seen.has(k)) continue; seen.add(k);
    if (!blockedIn(sc, x, y) && !onExit(sc, x, y)) return [x, y];
    for (const [dx, dy] of DIRV) if (inb(sc, x + dx, y + dy)) q.push([x + dx, y + dy]);
  }
  return [tx, ty];
}
function veil() {
  const f = $('#veil'); f.style.transition = 'none'; f.classList.add('on'); void f.offsetWidth; f.style.transition = '';
  requestAnimationFrame(() => requestAnimationFrame(() => f.classList.remove('on')));
}
// ent: 고른 이웃(사람 목록 · 우편함). 없으면 그 열쇠의 주인을 찾는다.
function enter(key, tx, ty, dir, quiet, ent) {
  const kind = key[0], owner = kind === 'v' ? null : key.slice(2);
  if (owner && owner !== S.sid) {
    const e = ent && ent.key === owner ? ent : ownerEntry(owner);
    if (!e || (kind === 'f' ? !e.farm : !e.house)) { UI.toast('그 이웃의 ' + (kind === 'f' ? '농장' : '집') + ' 모습을 아직 못 받았어요'); return false; }
  }
  if (S.deco.hold) cancelHold(); S.deco.on = false;
  S.scene = kind === 'v' ? SC.v : kind === 'f' ? SC.f : SC.h; S.owner = owner; S.sceneKey = key; S.lastFarm = S.lastHouse = null; S.ownerGone = 0;
  S.houseSolid = kind === 'h' ? houseSolid(viewedHouse()) : new Set();
  const [fx, fy] = safeSpot(S.scene, tx, ty);
  Object.assign(S.me, { x: fx * 16 + 8, y: fy * 16 + 11, dir, path: null, pending: null, moving: false });
  snapCamera(); veil(); UI.where(); UI.deco(); S.peopleDirty = true; netTick();
  if (owner && owner !== S.sid && !quiet) UI.toast(sceneLabelOf(key) + ' 구경 중 — 둘러보기만 할 수 있어요');
  return true;
}
// 구경 중에 이웃의 다른 장면을 못 받았으면 마을로 — 문이 막다른 길이 되지 않게. 실패한 출구는 내려설 때까지 다시 안 본다.
function takeExit(ex) {
  if (S.exitFail === ex) return; S.exitFail = null;
  const own = S.owner || S.sid; let ok = true;
  if (ex.to === 'farm') ok = enter('f:' + S.sid, 1, 10, 3);
  else if (ex.to === 'village') ok = enter('v', 38, 11, 2);
  else if (ex.to === 'house') ok = enter('h:' + own, 5, 7, 1);
  else if (ex.to === 'farmDoor') ok = enter('f:' + own, 5, 7, 0) || (own !== S.sid && enter('v', 38, 11, 2, true));
  if (!ok) S.exitFail = ex;
}
function closeSideNarrow() { if (matchMedia('(max-width:700px)').matches && !$('#side').hidden) toggleSide(); }
function visitFarm(owner, ent) { if (UI.modalOpen()) UI.close(); if (enter('f:' + owner, 1, 10, 3, false, ent)) closeSideNarrow(); }
function goToPeer(e) {
  if (!e.p) return; const tx = Math.floor(e.p.x / 16), ty = Math.floor((e.p.y - 4) / 16);
  // 그 이웃이 자기 농장 · 집에 있으면 그 사람으로 묶고, 남의 곳에 가 있으면 그곳 주인을 찾는다
  const ownPlace = e.p.sc !== 'v' && e.p.sc.slice(2) === e.key;
  if (enter(e.p.sc, tx + 1, ty, 2, false, ownPlace ? e : null)) closeSideNarrow();
}

// ---- 우편함: 사람마다 하나(허브가 찍은 번호 자리), 누르면 그 사람 농장으로 ------------------------
function refreshMail() {
  const owners = [], used = new Set();
  if (S.sidNum >= 0) { owners.push({ slot: S.sidNum, sid: S.sid, label: '내 우편함', col: lookShirt(S.save.look) }); used.add(S.sidNum); }
  for (const e of NET.peers.values()) {
    if (!e.p || e.sid < 0 || used.has(e.sid)) continue; used.add(e.sid);
    owners.push({ slot: e.sid, sid: e.key, label: nameOf(e), col: lookShirt(e.p.lk), ent: e });
  }
  const slots = SC.v.mailSlots;
  S.mail = owners.filter((o) => o.slot < slots.length).map((o) => Object.assign(o, { x: slots[o.slot][0], y: slots[o.slot][1] }));
  S.mailSolid = new Set(S.mail.map((m) => m.y * SC.v.w + m.x));
  if (S.scene === SC.v) unstick();
}
function actsHere() {
  const out = S.scene.acts.slice();
  if (S.scene === SC.v) for (const mb of S.mail) out.push({ kind: 'mail', x: mb.x, y: mb.y, w: 1, h: 1, label: mb.sid === S.sid ? '내 농장 가기' : mb.label + '네 농장 구경', mb });
  return out;
}
function actDist(a, mx, my) {
  const dx = mx < a.x ? a.x - mx : mx >= a.x + a.w ? mx - (a.x + a.w - 1) : 0;
  const dy = my < a.y ? a.y - my : my >= a.y + a.h ? my - (a.y + a.h - 1) : 0;
  return Math.max(dx, dy);
}
function nearestAct() {
  if (!S.scene || S.deco.on) return null; const [mx, my] = meTile(); let best = null, bd = 2;
  for (const a of actsHere()) { const d = actDist(a, mx, my); if (d <= 1 && d < bd) { best = a; bd = d; } }
  if (!best) return null;
  return { label: best.label, pt: [(best.x + best.w / 2) * 16, best.y * 16 - (best.kind === 'mail' ? 26 : 6)], act: best };
}
function actAt(tx, ty) { return actsHere().find((a) => tx >= a.x && ty >= a.y && tx < a.x + a.w && ty < a.y + a.h) || null; }
function openAct(a) {
  faceTo(a.x + (a.w - 1) / 2, a.y + (a.h - 1) / 2);
  if (a.kind === 'shop') UI.shop(); else if (a.kind === 'board') UI.board(); else if (a.kind === 'bin') UI.bin();
  else if (a.kind === 'mail') { if (a.mb.sid === S.sid) enter('f:' + S.sid, 1, 10, 3); else visitFarm(a.mb.sid, a.mb.ent); }
}

// ---- 걷기 -------------------------------------------------------------------
const keys = new Set();
const MOVE = { ArrowLeft: [-1, 0], KeyA: [-1, 0], ArrowRight: [1, 0], KeyD: [1, 0], ArrowUp: [0, -1], KeyW: [0, -1], ArrowDown: [0, 1], KeyS: [0, 1] };
const typing = () => { const a = document.activeElement; return !!a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA'); };
// 발 상자(10×6)가 걸친 칸들
function boxTiles(x, y) {
  const out = [], x0 = Math.floor((x - 5) / 16), x1 = Math.floor((x + 4.99) / 16), y0 = Math.floor((y - 6) / 16), y1 = Math.floor((y - 0.01) / 16);
  for (let ty = y0; ty <= y1; ty++) for (let tx = x0; tx <= x1; tx++) out.push([tx, ty]);
  return out;
}
const meBox = () => boxTiles(S.me.x, S.me.y);
const boxHits = (x, y) => boxTiles(x, y).filter(([tx, ty]) => blocked(tx, ty)).map(([tx, ty]) => tx + ',' + ty);
function boxFree(x, y) { return !boxHits(x, y).length; }
// 막힌 칸에 새로 들어가는 걸음은 막는다. 이미 걸친 칸 안에서 빠져나가는 걸음만 허용 — 벽을 뚫고 지나가지 못하게.
function tryMove(dx, dy) {
  const nx = S.me.x + dx, ny = S.me.y + dy, nb = boxHits(nx, ny);
  if (nb.length) { const ob = boxHits(S.me.x, S.me.y); if (!nb.every((k) => ob.includes(k))) return false; }
  S.me.x = nx; S.me.y = ny; return true;
}
// 발밑에 무엇이 새로 생기면(이웃이 가구를 놓음 · 우편함 자리 바뀜) 가장 가까운 빈칸으로 비켜 선다
// 집에서는 문 앞(5,7)까지 걸어갈 수 있는 칸만 — 가구로 둘러막힌 구석에 서거나 갇히지 않게(문 앞 칸은 늘 비어 있다)
const doorReach = (sc, x, y) => sc !== SC.h || (x === 5 && y === 7) || !!findPath(sc, x, y, 5, 7, (a, b) => blockedIn(sc, a, b));
function safeSpot(sc, tx, ty) { const [fx, fy] = freeNear(sc, tx, ty); return doorReach(sc, fx, fy) ? [fx, fy] : [5, 7]; }
function unstick() {
  if (!S.scene) return; const [mx, my] = meTile();
  if (boxFree(S.me.x, S.me.y) && doorReach(S.scene, mx, my)) return;
  const [fx, fy] = safeSpot(S.scene, mx, my);
  Object.assign(S.me, { x: fx * 16 + 8, y: fy * 16 + 11, path: null, pending: null });
}
function faceTo(tx, ty) { const [mx, my] = meTile(); const dx = tx - mx, dy = ty - my; if (!dx && !dy) return; S.me.dir = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 2 : 3) : dy < 0 ? 1 : 0; }
function walkTo(goals, pending) {
  const [sx, sy] = meTile(); let best = null;
  for (const [gx, gy] of goals) {
    if (blocked(gx, gy) && !(gx === sx && gy === sy)) continue;
    if (gx === sx && gy === sy) { best = []; break; }
    const p = findPath(S.scene, sx, sy, gx, gy, blocked); if (p && (!best || p.length < best.length)) best = p;
  }
  if (!best) { UI.toast('거기로는 못 가요'); return; }
  const cx = sx * 16 + 8, cy = sy * 16 + 11;
  if (Math.hypot(S.me.x - cx, S.me.y - cy) > 3) best.unshift([sx, sy]);
  S.me.path = best; S.me.pending = pending || null; S.me.stuck = 0;
  if (!best.length) arrive();
}
function around(x, y, w, h) {
  const out = [];
  for (let i = x - 1; i <= x + w; i++) for (let j = y - 1; j <= y + h; j++) if (i < x || j < y || i >= x + w || j >= y + h) out.push([i, j]);
  const [mx, my] = meTile(); return out.sort((a, b) => Math.abs(a[0] - mx) + Math.abs(a[1] - my) - Math.abs(b[0] - mx) - Math.abs(b[1] - my)).slice(0, 6);
}
function arrive() {
  const p = S.me.pending; S.me.pending = null; if (!p) return;
  if (p.tile) { faceTo(p.tile[0], p.tile[1]); doTool(p.tile[0], p.tile[1]); }
  else if (p.act) openAct(p.act);
}
function moveMe(dt) {
  if (UI.modalOpen()) { S.me.moving = false; return; }
  let ix = 0, iy = 0;
  if (!typing()) for (const k of keys) { const v = MOVE[k]; if (v) { ix += v[0]; iy += v[1]; } }
  if (ix || iy) { S.me.path = null; S.me.pending = null; }
  let vx = ix, vy = iy;
  if (!ix && !iy && S.me.path) {
    if (!S.me.path.length) { S.me.path = null; arrive(); }
    else {
      const [tx, ty] = S.me.path[0]; const gx = tx * 16 + 8, gy = ty * 16 + 11, dx = gx - S.me.x, dy = gy - S.me.y, d = Math.hypot(dx, dy);
      if (d <= Math.max(80 * dt, 0.5)) { S.me.x = gx; S.me.y = gy; S.me.path.shift(); if (!S.me.path.length) { S.me.path = null; arrive(); } }
      else { vx = dx / d; vy = dy / d; }
    }
  }
  const moving = !!(vx || vy);
  if (moving) {
    const len = Math.hypot(vx, vy); vx /= len; vy /= len; const sp = 80 * dt, ox = S.me.x, oy = S.me.y;
    tryMove(vx * sp, 0); tryMove(0, vy * sp);
    S.me.dir = Math.abs(vx) > Math.abs(vy) ? (vx < 0 ? 2 : 3) : vy < 0 ? 1 : 0; S.me.anim += dt * 8;
    if (S.me.path && Math.hypot(S.me.x - ox, S.me.y - oy) < sp * 0.2) { S.me.stuck += dt; if (S.me.stuck > 0.4) { S.me.path = null; S.me.pending = null; } } else S.me.stuck = 0;
  } else S.me.anim = 0;
  S.me.moving = moving;
  const [mx, my] = meTile(); const ex = onExit(S.scene, mx, my); if (ex) takeExit(ex); else S.exitFail = null;
}

// ---- 농사 · 말 · 감정 ----------------------------------------------------------
function setTool(i) { S.tool = clamp(i, 0, TOOLS.length - 1); UI.hotbar(); }
function swing() { const t = performance.now(); S.me.act = { k: S.tool, until: t + 260 }; S.ac = { i: ++S.acId, k: S.tool }; }
function cursorTile() {
  const h = S.hover; if (h) { const tx = Math.floor(h.x / 16), ty = Math.floor(h.y / 16); if (reachTile(tx, ty)) return [tx, ty]; }
  const [mx, my] = meTile(); const v = DIRV[S.me.dir]; return [mx + v[0], my + v[1]];
}
function doTool(tx, ty) {
  if (S.scene !== SC.f || !inField(tx, ty)) return false;
  if (S.owner !== S.sid) { UI.toast('남의 밭은 구경만 할 수 있어요'); return true; }
  const now = performance.now(); if (now < S.cool) return true; S.cool = now + 200;
  const i = (ty - FIELD.y) * FW + (tx - FIELD.x), t = S.save.farm.t, v = t[i], tool = TOOLS[S.tool], c = tCrop(v);
  const px = tx * 16 + 8, py = ty * 16 + 9;
  faceTo(tx, ty); swing();
  if (tool.k === 'hand') {
    if (ripe(v)) {
      S.save.crops[c]++; const reg = CROPS[c].regrow; t[i] = reg ? mkTile(1, 0, c, CROPS[c].days - reg) : mkTile(1, 0, -1, 0);
      burst(px, py - 6, [PAL.white, PAL.red07, PAL.gold][c], 10, true); float(px, py - 14, CROPS[c].n + ' +1'); farmChanged();
    } else if (c >= 0) UI.toast(CROPS[c].n + ' — ' + (CROPS[c].days - tStage(v)) + '일 더 자라야 해요');
    else if (!tTill(v)) UI.toast('괭이(2)로 땅을 갈아 보세요');
  } else if (tool.k === 'hoe') {
    if (!tTill(v)) { t[i] = mkTile(1, 0, -1, 0); burst(px, py, PAL.brown26, 8, false); farmChanged(); }
    else if (c < 0) UI.toast('이미 갈아 둔 땅이에요 — 씨앗(4 ~ 6)을 심어요');
  } else if (tool.k === 'can') {
    if (!tTill(v)) UI.toast('먼저 괭이로 땅을 갈아요');
    else if (!tWet(v)) { t[i] = v | 2; burst(px, py - 4, PAL.sky, 9, false); farmChanged(); }
  } else if (tool.seed != null) {
    const sd = tool.seed;
    if (!tTill(v)) UI.toast('먼저 괭이로 땅을 갈아요');
    else if (c >= 0) UI.toast('이미 ' + CROPS[c].n + '가 심겨 있어요');
    else if (S.save.seeds[sd] <= 0) UI.toast(CROPS[sd].n + ' 씨앗이 없어요 — 마을 가게에서 사요');
    else { t[i] = mkTile(1, tWet(v), sd, 0); S.save.seeds[sd]--; burst(px, py, PAL.yellow10, 5, false); farmChanged(); UI.hotbar(); }
  }
  return true;
}
function actFront() {
  if (S.deco.on) return;
  const [tx, ty] = cursorTile();
  if (doTool(tx, ty)) return;
  const a = nearestAct(); if (a) openAct(a.act);
}
// 새 말은 허브와 같은 통(셋, 0.7초마다 하나) — 넘치면 보내지 않는다(허브가 버린 말이 내 화면에만 남지 않게)
function say(m) {
  // 끊긴 동안 친 말은 보내지 않는다 — 내 화면에만 남고 다시 이어진 뒤 이웃에게 닿지 않을 수 있다(글은 칸에 둔다)
  if (!NET.connected) { UI.toast('연결이 끊겨 말을 보내지 못했어요 — 다시 이어지면 말해요'); return false; }
  const t = performance.now();
  S.sayTok = Math.min(SAY_TOKENS, S.sayTok + (t - S.sayTokT) / SAY_REFILL); S.sayTokT = t;
  if (S.sayTok < 1) { UI.toast('말이 너무 빨라요 — 잠깐 뒤에 말해요'); return false; }
  S.sayTok -= 1;
  S.me.bubble = { m, until: t + Math.min(9000, 3500 + m.length * 120) };
  S.says = [...S.says, { i: ++S.sayId, m, t: Date.now() }].slice(-3);
  UI.log(myName(), m); netTick();
  return true;
}
function emote(k) { S.me.emo = { k, until: performance.now() + 2600 }; S.emo = { i: ++S.emoId, k }; netTick(); }
function checkDay() {
  const d = dayNow(), f = S.save.farm;
  if (d < f.day) { f.day = d; markDirty(); return; } // 기기 시계가 뒤로 갔으면 오늘부터 다시 센다
  if (d === f.day) return;
  const days = Math.min(d - f.day, 7); let n = 0;
  for (let k = 0; k < days; k++) n += growDay(f.t, weatherOf(f.day + k) === 'rain');
  f.day = d; farmChanged();
  UI.sys(dayLabel(d) + '일 아침 · ' + WEATHER_KO[weatherOf(d)] + (n ? ' · 내 밭 ' + n + '칸이 자랐어요' : ''));
  if (n) UI.toast('새 날이에요 — 내 밭 ' + n + '칸이 자랐어요');
}

// ---- 집 꾸미기 ----------------------------------------------------------------
function setDeco(on) { if (!on && S.deco.hold) cancelHold(); S.deco.on = on; S.me.path = null; UI.deco(); }
function takeFromInv(id) {
  if (!S.save.inv[id]) return;
  if (S.deco.hold) cancelHold();
  S.deco.on = true; S.save.inv[id]--; if (!S.save.inv[id]) delete S.save.inv[id];
  S.deco.hold = { t: id, r: 0, from: 'inv' }; markDirty(); UI.deco();
}
function cancelHold() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  // 제자리에 그사이 내가 서 있으면 창고로
  const back = h.from === 'room' && canPlace(S.save.house, h.orig.t, h.orig.x, h.orig.y, null, S.scene === SC.h ? meBox() : null);
  if (back) { S.save.house.items.push(h.orig); houseChanged(); }
  else { S.save.inv[h.t] = (S.save.inv[h.t] || 0) + 1; markDirty(); if (h.from === 'room') UI.toast(FURN_BY[h.t].n + ' 창고에 넣었어요'); }
}
function stow() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  S.save.inv[h.t] = (S.save.inv[h.t] || 0) + 1; markDirty(); UI.toast(FURN_BY[h.t].n + ' 창고에 넣었어요'); UI.deco();
}
function decoClick(tx, ty) {
  const h = S.save.house, hold = S.deco.hold;
  if (hold) {
    if (h.items.length >= HOUSE_MAX) { UI.toast('집에는 가구를 ' + HOUSE_MAX + '개까지 둘 수 있어요'); return; }
    if (canPlace(h, hold.t, tx, ty, null, meBox())) {
      h.items.push({ t: hold.t, x: tx, y: ty, r: hold.r }); S.deco.hold = null; houseChanged();
      const f = FURN_BY[hold.t]; burst((tx + f.w / 2) * 16, (ty + f.h) * 16 - 4, PAL.sparkle, 8, true); UI.deco();
    } else UI.toast('여기엔 놓을 수 없어요');
    return;
  }
  const it = itemAt(h, tx, ty);
  if (it) { h.items.splice(h.items.indexOf(it), 1); S.deco.hold = { t: it.t, r: it.r, from: 'room', orig: it }; houseChanged(); UI.deco(); }
}

// ---- 누르기 · 키 --------------------------------------------------------------
function toWorld(ev) {
  const r = cv.getBoundingClientRect();
  return [((ev.clientX - r.left) * V.dpr + Math.round(V.camX * V.S)) / V.S, ((ev.clientY - r.top) * V.dpr + Math.round(V.camY * V.S)) / V.S];
}
function clickWorld(wx, wy) {
  const tx = Math.floor(wx / 16), ty = Math.floor(wy / 16);
  if (S.deco.on && S.scene === SC.h && S.owner === S.sid) { decoClick(tx, ty); return; }
  if (S.scene === SC.f && inField(tx, ty)) {
    if (reachTile(tx, ty)) { doTool(tx, ty); return; }
    walkTo(around(tx, ty, 1, 1), { tile: [tx, ty] }); return;
  }
  const a = actAt(tx, ty);
  if (a) { const [mx, my] = meTile(); if (actDist(a, mx, my) <= 1) openAct(a); else walkTo(around(a.x, a.y, a.w, a.h), { act: a }); return; }
  if (!blocked(tx, ty)) walkTo([[tx, ty]]); else walkTo(around(tx, ty, 1, 1));
}
function bindInput() {
  cv.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0) return; cv.focus({ preventScroll: true }); S.ptrType = ev.pointerType; S.ptrT = performance.now();
    const [wx, wy] = toWorld(ev); S.hover = { x: wx, y: wy }; clickWorld(wx, wy);
  });
  cv.addEventListener('pointermove', (ev) => { const [wx, wy] = toWorld(ev); S.hover = { x: wx, y: wy }; });
  cv.addEventListener('pointerleave', () => (S.hover = null));
  cv.addEventListener('contextmenu', (ev) => ev.preventDefault());
  addEventListener('keydown', (ev) => {
    if (UI.modalOpen()) { if (ev.key === 'Escape') { ev.preventDefault(); UI.close(); } else if (ev.key === 'Tab') UI.trapTab(ev); return; }
    if (typing()) return;
    const tag = ev.target && ev.target.tagName;
    if (tag === 'BUTTON' && (ev.code === 'Space' || ev.code === 'Enter')) return;
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const k = ev.code;
    if (MOVE[k]) { keys.add(k); ev.preventDefault(); }
    else if (k === 'Space' || k === 'KeyE') { ev.preventDefault(); if (!ev.repeat) actFront(); }
    else if (k === 'Enter') { ev.preventDefault(); $('#sayIn').focus(); }
    else if (/^Digit[1-6]$/.test(k)) setTool(+k.slice(5) - 1);
    else if (k === 'KeyR' && S.deco.hold) S.deco.hold.r ^= 1;
    else if ((k === 'Delete' || k === 'Backspace') && S.deco.hold) { ev.preventDefault(); stow(); }
    // 쓴 Esc 만 막는다 — 닫을 것이 없을 때의 Esc 는 바깥 틀이 받아 떠 있는 판을 닫는다
    else if (k === 'Escape') { if (S.deco.hold) { ev.preventDefault(); cancelHold(); UI.deco(); } else if (S.deco.on) { ev.preventDefault(); setDeco(false); } }
  });
  addEventListener('keyup', (ev) => keys.delete(ev.code));
  addEventListener('blur', () => keys.clear());
  // 게임 안 입력은 부모에게 알린다(로그인 늘리기 입력으로 센다) — 5초에 한 번까지
  const poke = () => { const t = performance.now(); if (t - S.actT < 5000) return; S.actT = t; bridgeCall(() => BRIDGE.activity()); };
  for (const type of ['pointerdown', 'keydown', 'wheel']) addEventListener(type, poke, { capture: true, passive: true });
  new ResizeObserver(() => resize()).observe($('#stage'));
  addEventListener('pagehide', () => { if (S.dirty) writeSave(); netClose(); });
}

// ---- 돌림 --------------------------------------------------------------------
let lastT = performance.now();
function update(dt) {
  moveMe(dt);
  const k = 1 - Math.exp(-dt * 12);
  for (const e of NET.peers.values()) if (e.p) { e.rx += (e.p.x - e.rx) * k; e.ry += (e.p.y - e.ry) * k; }
  const [cx, cy] = camTarget(); const ck = 1 - Math.exp(-dt * 9); V.camX += (cx - V.camX) * ck; V.camY += (cy - V.camY) * ck;
  if (Math.abs(cx - V.camX) < 0.05) V.camX = cx; if (Math.abs(cy - V.camY) < 0.05) V.camY = cy;
  stepFx(dt); netTick();
}
function frame(t) {
  S.raf = 0; if (S.hidden) return;
  const dt = Math.min(0.05, Math.max(0, (t - lastT) / 1000)); lastT = t;
  try { update(dt); draw(t); } catch (err) { if (!S.err) { S.err = 1; console.error(err); UI.toast('화면을 그리다 문제가 생겼어요 — 커뮤니티 화면을 다시 열어 주세요'); } }
  S.raf = requestAnimationFrame(frame);
}
function slowTick() {
  const now = performance.now();
  UI.hud(); UI.net(); UI.peopleTick(); checkDay(); measureInsets(); forgetHeard();
  // 주인이 5초 넘게 안 보이면 마을로(다시 붙는 몇 초는 기다린다)
  if (S.owner && S.owner !== S.sid) {
    if (ownerEntry(S.owner)) S.ownerGone = 0;
    else if (!S.ownerGone) S.ownerGone = now;
    else if (now - S.ownerGone > 5000) { UI.toast('이웃이 나가서 마을로 돌아왔어요'); enter('v', 38, 11, 2, true); }
  }
  if (S.dirty && now - (S.savedAt || 0) > 2000) { S.savedAt = now; writeSave(); }
}
// 화면이 숨으면(다른 탭 · 다른 화면) 그리기 · 타이머를 멈추고 저장한다. 다시 보이면 숨은 동안 다른 창이 쓴 판을 먼저 불러오고(사건을 못 들었어도) 잇는다
function startLoops() {
  if (!S.slowT) { S.slowT = setInterval(slowTick, 500); slowTick(); }
  if (!S.raf) S.raf = requestAnimationFrame((t) => { lastT = t; frame(t); });
}
function stopLoops() {
  if (S.slowT) { clearInterval(S.slowT); S.slowT = 0; }
  if (S.raf) { cancelAnimationFrame(S.raf); S.raf = 0; }
}
function onHidden(h) {
  h = !!h; if (h === S.hidden) return; S.hidden = h;
  if (h) { if (UI.modalOpen()) UI.close(); keys.clear(); S.me.path = null; S.me.pending = null; if (S.dirty) writeSave(); stopLoops(); }
  else { pullSave(); startLoops(); }
}
// 부모(커뮤니티 화면) 없이 열면 게임을 세우지 않는다
function showOutside() {
  document.body.textContent = '';
  document.body.append(el('p', 'outside', '커뮤니티 화면에서 열어 주세요'));
}
function boot() {
  if (!BRIDGE || !BRIDGE.room) { showOutside(); return; }
  buildArt(); SC.v = buildVillage(); SC.f = buildFarm(); SC.h = buildHouse();
  syncMe();
  const me = bridgeCall(() => BRIDGE.me(), null);
  S.saveKey = me && typeof me.saveKey === 'string' && SAVE_KEY_RE.test(me.saveKey) ? me.saveKey : null;
  if (!S.saveKey) store.ok = false;
  try { localStorage.setItem(SAVE_PREFIX + 'probe', '1'); localStorage.removeItem(SAVE_PREFIX + 'probe'); } catch { store.ok = false; }
  const fresh = loadSave();
  S.farmEnc = encFarm(S.save.farm.t); S.houseEnc = encHouse(S.save.house);
  UI.init(); bindInput(); refreshMail();
  S.scene = SC.v; resize();
  enter('v', 20, 14, 1, true);
  checkDay();
  startLoops();
  netInit();
  watchSave();
  if (!store.ok) UI.sys('이 브라우저에서는 저장이 안 돼요 — 화면을 닫으면 처음부터 다시 시작해요.');
  if (fresh) {
    UI.sys('마을 광장에 왔어요.');
    setTimeout(() => UI.toast('방향키(WASD)로 걷고, 땅을 누르면 걸어가요'), 900);
    setTimeout(() => UI.toast('동쪽 길로 가면 내 농장 · Enter로 말하기'), 4200);
  }
  cv.focus({ preventScroll: true });
}
boot();
