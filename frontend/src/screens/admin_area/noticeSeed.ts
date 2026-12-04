// Purpose: Admin 「공지」 끝 시각 칸 심기 판정 — 손대지 않은 기본값이 지났나(지금 notice_admin.stale_seed 와 같은 판정).
// 칸 값은 `HH:MM`, 심은 끝은 서버가 준 ISO(날짜 · 한국 시각대까지 — `2026-12-04T15:00:00+09:00`), 지금은 묶음이 실은 서버 시각이다.

/** 끝 시각 칸이 손대지 않은 기본값 그대로이고 그 기본값이 지났나 — 그러면 새 기본값으로 다시 심는다. 사람이 고른 값(심은 시각과
 *  다름)은 지났어도 거짓이다. 심은 끝 · 지금을 읽지 못하거나 시각대가 없으면 거짓(지금 판정과 같게). */
export function staleSeed(until: string | null, seed: string | null, now: string | null | undefined): boolean {
  if (until === null || seed === null || !now) return false
  if (!/[+-]\d\d:\d\d$|Z$/.test(seed)) return false
  const at = Date.parse(seed)
  const moment = Date.parse(now)
  if (Number.isNaN(at) || Number.isNaN(moment)) return false
  return seed.slice(11, 16) === until && at <= moment
}

export type SeedValue = { until: string; seed: string }

/** 서버 답(확인 · 보냄 · 거부)에 실린 칸 값 — `{until, seed}` 꼴이 아니면 null. */
export function seedOf(value: unknown): SeedValue | null {
  if (!value || typeof value !== 'object') return null
  const { until, seed } = value as Record<string, unknown>
  return typeof until === 'string' && typeof seed === 'string' ? { until, seed } : null
}
