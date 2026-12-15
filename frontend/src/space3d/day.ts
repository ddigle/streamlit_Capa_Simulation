// Purpose: 3D 보기 기준일 칸의 날짜 셈 — 층 보기 data 의 오늘 · 범위 · 고정을 읽고, 하루 옮긴 날을 낸다.
// 서는 조건은 도면 페이더(editor.js FADER · ASOF_PINNED)와 같다 — 오늘이 범위 안일 때만 서고, 색 기준 「필요 단축」 이면 고정 글을 함께 싣는다.
import type { EditorData } from '../space/bridge.ts'
import { dayIndex, stepDay } from '../ui/stlike/dateRange.ts'

/** 기준일을 넘길 수 있는 범위 — 업무 오늘 · 처음 날 · 마지막 날, 오늘로 묶인 동안의 까닭 글(pinned). */
export type FloorDays = { today: string; min: string; max: string; pinned: string | null }

function dayOr(value: unknown): string | null {
  return typeof value === 'string' && dayIndex(value) !== null ? value : null
}

/** 층 보기 data 의 오늘 · 범위 · 고정 — 날짜 꼴이 아니거나 오늘이 범위 밖이면 null(기준일 칸이 서지 않는다). */
export function floorDays(data: EditorData): FloorDays | null {
  const today = dayOr(data['today'])
  const min = dayOr(data['asOfMin'])
  const max = dayOr(data['asOfMax'])
  if (today === null || min === null || max === null || today < min || today > max) return null
  const pinned = data['asOfPinned']
  return { today, min, max, pinned: typeof pinned === 'string' && pinned !== '' ? pinned : null }
}

/** 하루 옮긴 날 — 범위 끝에서 멈춘다(셈은 공용 날짜 판과 같은 stepDay). */
export function nextDay(day: string, delta: 1 | -1, days: FloorDays): string {
  return stepDay(day, delta < 0 ? 'ArrowLeft' : 'ArrowRight', false, days.min, days.max) ?? day
}
