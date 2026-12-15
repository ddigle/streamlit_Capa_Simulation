// Purpose: 사람 누르기 판정 — 누른 세상 점이 어느 사람 상자(personBox) 안인지 보고, 겹치면 앞에 보이는 사람 하나를 고른다(순수 — DOM · 캔버스 · 다리 0).
import { personBox } from './look.js';

// 사람 하나 = { k: 열쇠, x · y: 발 점(세상 좌표), lk: 모습 글자, lx: 꾸밈, po: 자세 }. 그림은 발 점을 반올림한 자리에 놓이므로 상자도 반올림한
// 발 점에서 잰다. 상자의 왼쪽 · 위 끝은 안, 오른쪽 · 아래 끝(x + w · y + h)은 밖이다
export function personHit(p, wx, wy) {
  const b = personBox(p.lk, p.lx, p.po), x = Math.round(p.x) + b.x, y = Math.round(p.y) + b.y;
  return wx >= x && wx < x + b.w && wy >= y && wy < y + b.h;
}
// 누른 점에 든 사람의 열쇠 — 없으면 null. 겹치면 발 점 y 가 큰(아래에 선) 사람이 앞에 그려지므로 그 사람을 고르고, y 가 같으면 목록에서 뒤에 든 사람
// (그리기는 y 차례로 늘어놓되 같은 y 는 넣은 차례 그대로 그려 뒤에 든 것이 위에 보인다). 목록은 그리기와 같은 차례(이웃들 · 맨 끝에 나)로 준다
export function pickPerson(list, wx, wy) {
  let best = null;
  for (const p of list) if (personHit(p, wx, wy) && (best === null || p.y >= best.y)) best = p;
  return best ? best.k : null;
}
