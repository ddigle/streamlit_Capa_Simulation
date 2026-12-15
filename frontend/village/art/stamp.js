// Purpose: 텃밭마을 출석 도장 그림 — 둥근 붉은 테 안의 새싹 한 장을 코드로 굽는다(카드는 그대로, 게시판은 두 배로 쓴다).
import { RAMP } from '../palette.js';
import { mk, kit, rim, chk, eachOval, inOval } from './kit.js';

let baked = null;
// 19×19 — 가운데 점 (8, 8) · 반지름 8(둘레 1px 는 테두리 자리). 빛은 다른 물건처럼 왼쪽 위에서
export function stampSprite() {
  if (baked) return baked;
  const [c, x] = mk(19, 19), k = kit(x), A = RAMP.apple, P = RAMP.plaster, G = RAMP.greens;
  eachOval(8, 8, 8, 8, (X, Y) => {
    const lit = X + Y - 16 + (chk(X, Y) ? 1 : -1);
    if (inOval(X, Y, 8, 8, 6, 6)) k.px(X, Y, lit < -7 ? P[4] : lit > 7 ? P[2] : P[3]);
    else k.px(X, Y, A[lit < -8 ? 3 : lit > 8 ? 1 : 2]);
  });
  // 새싹 — 줄기 · 왼쪽 잎 · 오른쪽 잎
  k.P(8, 8, 1, 5, G[1]); k.P(7, 12, 3, 1, G[0]);
  k.P(4, 6, 3, 2, G[2]); k.P(4, 5, 2, 1, G[3]); k.px(4, 6, G[4]); k.P(5, 8, 3, 1, G[1]); k.px(7, 7, G[2]);
  k.P(10, 5, 3, 2, G[2]); k.P(11, 4, 2, 1, G[3]); k.px(11, 5, G[4]); k.P(9, 7, 3, 1, G[1]); k.px(9, 6, G[2]);
  return (baked = rim(c));
}
