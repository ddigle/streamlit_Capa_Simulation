// Purpose: 탭 줄 새 글(React 전용 글 표 api/shell_texts.py — 껍데기 목록 texts.tabs 에 합쳐 옴)을 읽는 자리 — 상한 알림의 닫을 후보 글(개편 shell-01)과 탭 메뉴 글(shell-03).
// 새 열쇠 넷의 꼴은 껍데기 목록 꼴(api/types.ts Manifest.texts.tabs — 선택 열쇠)에 있다. 새 글이 없으면(옛 목록) 지금 글로 물러선다.
import type { Manifest } from '../api/types.ts'
import { fill } from './PageTabs.tsx'

/** 껍데기 목록의 탭 줄 글 꼴 그대로(지금 글 여덟 + React 전용 선택 글 넷) — 따로 넓힌 꼴이 아니라 부르는 쪽이 옛 이름으로 읽게 둔 별칭. */
export type ReformTabTexts = Manifest['texts']['tabs']

/** 탭 상한 알림 전문 — 닫을 후보(`pick` — 그 탭 이름)가 있으면 후보를 짚는 새 틀, 없으면(모두 점 · 새 글 없음) 지금 글 그대로. */
export function limitNotice(texts: ReformTabTexts, values: { label: string; max: number; pick: string | null }): string {
  if (values.pick !== null && texts.limit_pick) return fill(texts.limit_pick, { label: values.label, max: values.max, pick: values.pick })
  return fill(texts.limit, { label: values.label, max: values.max })
}
