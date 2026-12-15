// Purpose: 놀이 넷의 화면 쪽 셈 — 신발 게이지(각도 바늘 · 힘 막대) · 던진 신발의 궤적 점 · 남은 초 글 · 오목 이긴 줄 · 한도 값(순수 — DOM · 캔버스 · 다리 0).

// 한도 — 허브(api/community_games.py)와 같은 값이고 tests/fixtures/community/village_play.json 의 limits 가 둘을 함께 본다.
// shown 은 놀이마다 한 번에 보여 주는 초, angle · power 는 게이지의 두 끝, slip 은 헛디딤이 시작하는 힘, wind 는 바람의 끝(0.1m/s)
export const PLAY = Object.freeze({
  size: 15, five: 5, shown: Object.freeze({ om: 30, rp: 10, ho: 10, sh: 15 }),
  angle: Object.freeze([10, 80]), power: Object.freeze([0, 100]), slip: 97, wind: 30, throws: 3,
});

// ---- 신발 게이지 ------------------------------------------------------------
// 삼각파 — 한 왕복(round ms)에 두 끝을 한 번씩 찍는다. ms 는 게이지가 움직이기 시작한 뒤 지난 시간이고 처음은 낮은 끝이다
const AIM_MS = 2400, PUSH_MS = 1600;
function swing(ms, round, [lo, hi]) {
  const p = (Math.max(0, ms) % round) / round;
  return Math.round(lo + (hi - lo) * (p < 0.5 ? p * 2 : 2 - p * 2));
}
export const aimAt = (ms) => swing(ms, AIM_MS, PLAY.angle);
export const pushAt = (ms) => swing(ms, PUSH_MS, PLAY.power);

// ---- 던진 신발 ----------------------------------------------------------------
// 허브의 거리 식과 같은 길(뉴턴 포물선 + 바람)을 그리되 끝은 허브가 준 거리 d(0.1m)에 맞춘다 — 거리를 정하는 것은 허브뿐이다.
// k 는 나는 시간의 몫(0 ~ 1), 답은 [앞으로 간 m, 높이 m]. 시간을 넘겨 던지지 못한 번(a · f 가 null)은 제자리다
const GRAVITY = 9.8;
export function flightAt(k, { a, f, w, d }) {
  if (k >= 1) return [d / 10, 0];
  if (k <= 0 || a === null || f === null) return [0, 0];
  const v = 5 + 0.13 * f, r = (a * Math.PI) / 180, T = (2 * v * Math.sin(r)) / GRAVITY, slip = f >= PLAY.slip ? 0.5 : 1;
  const ahead = (t) => v * Math.cos(r) * t + 0.05 * w * t * t, t = k * T, end = ahead(T);
  // 맞바람에 던진 자리보다 뒤로 밀린 것은 끝을 던진 자리로 끌어 온다(늘이면 0 으로 나눈다)
  const x = end > 0.05 ? (ahead(t) * d) / 10 / end : ahead(t) + k * (d / 10 - end);
  return [x, slip * (v * Math.sin(r) * t - (GRAVITY / 2) * t * t)];
}

// ---- 글 · 오목 ------------------------------------------------------------------
// 남은 초 — 남은 ms 를 올림한다(1ms 라도 남았으면 1초)
export const secText = (ms) => Math.ceil(Math.max(0, ms) / 1000) + '초';

// (x, y) 돌을 지나는 같은 색 다섯 이상 줄의 칸들 — 없으면 빈 목록. 여럿이면 가로 · 세로 · 내려오는 빗금 · 올라가는 빗금 차례의 첫 줄(허브와 같은 차례)
const LINE_STEPS = [[1, 0], [0, 1], [1, 1], [1, -1]];
export function fiveLine(bd, x, y) {
  const n = PLAY.size, at = (X, Y) => (X >= 0 && Y >= 0 && X < n && Y < n ? bd[Y * n + X] : '0'), me = at(x, y);
  if (me === '0') return [];
  for (const [dx, dy] of LINE_STEPS) {
    const line = [[x, y]];
    for (let i = 1; at(x - dx * i, y - dy * i) === me; i++) line.unshift([x - dx * i, y - dy * i]);
    for (let i = 1; at(x + dx * i, y + dy * i) === me; i++) line.push([x + dx * i, y + dy * i]);
    if (line.length >= PLAY.five) return line;
  }
  return [];
}
