// Purpose: 텃밭마을 도트 그림 도우미 — 캔버스 짓기 · 사각 · 타원 · 두 테두리 · 뒤집기 · 여백 손잡이와 색 사다리로 그늘 · 빛을 넣는 손잡이(kit) · 글자 도트판 · 점 그림자 · 그림의 점에 몸이 있나를 둔다.
import { PAL, RAMP } from '../palette.js';
import { clamp, hexRGB } from '../base.js';

// ---- 그림: 이미지 파일 없이 코드로 그린 도트 그림 ------------------------------
export function mk(w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d'); x.imageSmoothingEnabled = false; return [c, x];
}
export function R(x, X, Y, W, H, col) { x.fillStyle = col; x.fillRect(X, Y, W, H); }
function ell(x, cx, cy, rx, ry, col) {
  x.fillStyle = col;
  for (let dy = -ry; dy <= ry; dy++) {
    const h = Math.floor(rx * Math.sqrt(Math.max(0, 1 - (dy * dy) / (ry * ry || 1))) + 0.35);
    x.fillRect(cx - h, cy + dy, h * 2 + 1, 1);
  }
}
// 불투명한 칸 둘레에 1px 테두리를 둘러 도트 그림 맛을 낸다.
export function outline(c, col = PAL.outline) {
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
// 그림의 점 (X, Y) 에 몸이 있나 — 빈 점과 반투명한 그늘(알파 절반 아래)은 몸이 아니다. 그림마다 새 본에 옮겨 한 번만 읽는다(테두리를 두르며 읽은 캔버스를
// 다시 읽으면 브라우저가 거듭 읽는다고 알린다)
const READ = new WeakMap();
export function inked(spr, X, Y) {
  const w = spr.width, h = spr.height; if (X < 0 || Y < 0 || X >= w || Y >= h) return false;
  let a = READ.get(spr);
  if (!a) { const x = mk(w, h)[1]; x.drawImage(spr, 0, 0); a = x.getImageData(0, 0, w, h).data; READ.set(spr, a); }
  return a[(Y * w + X) * 4 + 3] > 127;
}
export function mirror(c) { const [m, x] = mk(c.width, c.height); x.translate(c.width, 0); x.scale(-1, 1); x.drawImage(c, 0, 0); return m; }
// 바깥 1px 여백을 둔 그리기 손잡이(테두리 자리)
export function pen(x) {
  return {
    P: (X, Y, W, H, col) => R(x, X + 1, Y + 1, W, H, col),
    E: (cx, cy, rx, ry, col) => ell(x, cx + 1, cy + 1, rx, ry, col),
  };
}

// ---- 색 사다리로 그리는 도우미 -----------------------------------------------------
// 빛은 늘 왼쪽 위에서 온다. 색은 palette.js 의 RAMP(재료마다 다섯 단 — 0 이 가장 어둡다)에서만 고른다.
// 글자 도트판 범례가 부르는 색 이름 — 「사다리.단」 또는 PAL 이름
function colorOf(name) {
  const m = /^([a-z]+)\.(\d)$/.exec(name);
  if (m) return RAMP[m[1]][+m[2]];
  return PAL[name];
}
// 타원 안 점 — ell 과 같은 줄 폭
export function inEll(X, Y, cx, cy, rx, ry) {
  const dy = Y - cy; if (dy < -ry || dy > ry) return false;
  const h = Math.floor(rx * Math.sqrt(Math.max(0, 1 - (dy * dy) / (ry * ry || 1))) + 0.35);
  return Math.abs(X - cx) <= h;
}
export function eachEll(cx, cy, rx, ry, fn) {
  for (let dy = -ry; dy <= ry; dy++) {
    const h = Math.floor(rx * Math.sqrt(Math.max(0, 1 - (dy * dy) / (ry * ry || 1))) + 0.35);
    for (let dx = -h; dx <= h; dx++) fn(cx + dx, cy + dy);
  }
}
// 위 · 아래 끝 줄이 한 점으로 솟지 않는 타원 — 넓고 납작한 것(분수 테 · 물 받침)에 쓴다
const ovalHalf = (dy, rx, ry) => Math.floor(rx * Math.sqrt(Math.max(0, 1 - (dy / (ry + 0.5)) ** 2)) + 0.35);
export const inOval = (X, Y, cx, cy, rx, ry) => Math.abs(Y - cy) <= ry && Math.abs(X - cx) <= ovalHalf(Y - cy, rx, ry);
export function eachOval(cx, cy, rx, ry, fn) {
  for (let dy = -ry; dy <= ry; dy++) { const h = ovalHalf(dy, rx, ry); for (let dx = -h; dx <= h; dx++) fn(cx + dx, cy + dy); }
}
export const chk = (X, Y) => ((X + Y) & 1) === 0;
// 그림 도우미 — pen 처럼 바깥 1px 여백(테두리 자리)을 둔다. 사다리 r 은 다섯 단 색 목록
export function kit(x) {
  const px = (X, Y, col) => { x.fillStyle = col; x.fillRect(X + 1, Y + 1, 1, 1); };
  const P = (X, Y, W, H, col) => R(x, X + 1, Y + 1, W, H, col);
  const E = (cx, cy, rx, ry, col) => ell(x, cx + 1, cy + 1, rx, ry, col);
  // 두 단 바둑 섞기
  const D = (X, Y, W, H, col, par = 0) => { for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) if (chk(X + i, Y + j) === !par) px(X + i, Y + j, col); };
  // 위 · 왼쪽 밝게, 아래 · 오른쪽 어둡게(가운데 단 = base)
  const box = (X, Y, W, H, r, base = 2) => {
    const s = (d) => r[clamp(base + d, 0, r.length - 1)];
    P(X, Y, W, H, s(0)); P(X, Y, W, 1, s(1)); P(X, Y, 1, H, s(1)); P(X, Y + H - 1, W, 1, s(-1)); P(X + W - 1, Y, 1, H, s(-1)); px(X, Y, s(2));
  };
  // 왼쪽 위에서 빛을 받는 둥근 덩어리
  const ball = (cx, cy, rx, ry, r, lo = 0, hi = r.length - 1, gain = 4.2) => {
    const hx = cx - rx * 0.38, hy = cy - ry * 0.42;
    eachEll(cx, cy, rx, ry, (X, Y) => {
      const d = Math.hypot((X - hx) / (rx * 1.35 + 0.5), (Y - hy) / (ry * 1.35 + 0.5));
      const v = 4 - d * gain + (chk(X, Y) ? 0.16 : -0.16);
      px(X, Y, r[clamp(Math.round(v), lo, hi)]);
    });
  };
  // 글자 도트판 — 한 글자가 한 점, '.' 은 빈칸, 범례는 글자 → 색 이름
  const dots = (X, Y, rows, leg) => rows.forEach((row, j) => { for (let i = 0; i < row.length; i++) { const k = row[i]; if (k !== '.') px(X + i, Y + j, colorOf(leg[k])); } });
  return { px, P, E, D, box, ball, dots };
}
// 색 테두리 — 빈 칸 둘레를 옆 칸 색의 짙은 꼴로 두른다(아래 · 오른쪽 가장자리는 더 짙게). 한 그림에 한 번만(점 읽기가 한 번이게)
export function rim(c, mixOut = 0.35) {
  const x = c.getContext('2d'); const w = c.width, h = c.height;
  const d = x.getImageData(0, 0, w, h); const a = d.data; const o = new Uint8ClampedArray(a);
  const at = (X, Y) => (X >= 0 && Y >= 0 && X < w && Y < h && a[(Y * w + X) * 4 + 3] > 0 ? (Y * w + X) * 4 : -1);
  const [or, og, ob] = hexRGB(PAL.outline);
  for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
    const i = (Y * w + X) * 4; if (a[i + 3] > 0) continue;
    // 위 칸이 차 있으면 이 칸은 아래 가장자리, 왼쪽이 차 있으면 오른쪽 가장자리
    const cand = [[at(X, Y - 1), 0.66], [at(X - 1, Y), 0.62], [at(X + 1, Y), 0.5], [at(X, Y + 1), 0.46]].find((q) => q[0] >= 0);
    if (!cand) continue;
    const [j, k] = cand; const f = 1 - k;
    o[i] = Math.round(a[j] * f * (1 - mixOut) + or * mixOut);
    o[i + 1] = Math.round(a[j + 1] * f * (1 - mixOut) + og * mixOut);
    o[i + 2] = Math.round(a[j + 2] * f * (1 - mixOut) + ob * mixOut);
    o[i + 3] = 255;
  }
  x.putImageData(new ImageData(o, w, h), 0, 0); return c;
}
// 바닥 그림자 — 점으로 찍은 타원(가운데는 짙게, 가장자리는 바둑 섞기). 크기(rx, ry)마다 한 번 굽고, 가운데 점이 (rx + 1, ry + 1)이다
const SHADOWS = new Map();
export function shadowSprite(rx, ry) {
  const key = rx * 64 + ry; let c = SHADOWS.get(key); if (c) return c;
  const cx = rx + 1, cy = ry + 1, x = (c = mk(cx * 2 + 1, cy * 2 + 1)[0]).getContext('2d');
  eachEll(cx, cy, rx + 1, ry + 1, (X, Y) => { if (inEll(X, Y, cx, cy, rx, ry) || chk(X, Y)) R(x, X, Y, 1, 1, PAL.groundShadow); });
  eachEll(cx, cy, Math.max(1, rx - 2), Math.max(0, ry - 1), (X, Y) => R(x, X, Y, 1, 1, PAL.groundShadow));
  SHADOWS.set(key, c); return c;
}
