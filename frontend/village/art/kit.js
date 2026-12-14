// Purpose: 텃밭마을 도트 그림 도우미 — 캔버스 짓기 · 사각 · 타원 · 테두리 · 뒤집기 · 여백 손잡이를 둔다.
import { PAL } from '../palette.js';
import { hexRGB } from '../base.js';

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
export function mirror(c) { const [m, x] = mk(c.width, c.height); x.translate(c.width, 0); x.scale(-1, 1); x.drawImage(c, 0, 0); return m; }
// 바깥 1px 여백을 둔 그리기 손잡이(테두리 자리)
export function pen(x) {
  return {
    P: (X, Y, W, H, col) => R(x, X + 1, Y + 1, W, H, col),
    E: (cx, cy, rx, ry, col) => ell(x, cx + 1, cy + 1, rx, ry, col),
  };
}
