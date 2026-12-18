// Purpose: 개선 보고 쪽 재료(순수) — 보고 답을 세 섹션(1쪽 한눈에 · 완료 카드 · 목록)의 칸 목록으로 나누고 칸마다 그릴 값을 싣는다. 높이는 인쇄 문서에서 재어 붙인다(sheet.ts).
// 1쪽: 타일 → 층별 · 분류별 막대 → 층 도면(한 줄 셋, 넘치면 다음 쪽) · 범례 → 완료 줄. 2쪽부터: 완료 카드마다 한 칸. 마지막: 진행 중 줄 → 기간에 든 카드 모두.
// 쪽 머리(제목 · 기간 · 조건 줄)와 쪽 번호 줄은 칸이 아니라 쪽 틀이다(sheet.ts — 쪽마다 같은 높이).
// 목록 이름 · 칸 id 는 쪽 나눔(paginate.ts)의 「이어짐」 · 보증 시험이 읽는다. 날짜는 보드 꼴 「26.11.16」.
import type { ImproveCategory, ImproveReportCard, ImproveReportLine, ImproveReportView, ImproveSketch } from '../../improve/types.ts'

/** 층 도면 한 줄의 그림 수. */
export const SKETCHES_PER_ROW = 3

export type ListName = 'done' | 'doing' | 'listed'
export type FixedDraw =
  | { draw: 'tiles' }
  | { draw: 'bars' }
  | { draw: 'caption'; text: string }
  | { draw: 'sketches'; sketches: readonly ImproveSketch[] }
  | { draw: 'legend' }
  | { draw: 'none'; text: string }
export type Spec =
  | ({ kind: 'fixed'; id: string; keep?: boolean } & FixedDraw)
  | { kind: 'row'; id: string; list: ListName; line: ImproveReportLine }
  | { kind: 'card'; id: string; card: ImproveReportCard }
export type SpecSection = { id: 'summary' | 'done' | 'lists'; specs: readonly Spec[] }

export type SpecWords = {
  sketches: string
  doneList: (n: number) => string
  doingList: (n: number) => string
  listed: (n: number) => string
  noDone: string
  noDoing: string
}

function chunks<T>(items: readonly T[], size: number): T[][] {
  const out: T[][] = []
  for (let at = 0; at < items.length; at += size) out.push(items.slice(at, at + size))
  return out
}

function rows(list: ListName, lines: readonly ImproveReportLine[]): Spec[] {
  return lines.map((line) => ({ kind: 'row', id: `${list}-${line.no}`, list, line }))
}

/** 보고 답 → 섹션 칸 목록. 완료 카드가 없으면 「완료」 섹션을, 기간에 든 카드가 없으면 「목록」 섹션을 두지 않는다(1쪽만). */
export function reportSpecs(view: ImproveReportView, words: SpecWords): SpecSection[] {
  const summary: Spec[] = [
    { kind: 'fixed', id: 'tiles', draw: 'tiles' },
    { kind: 'fixed', id: 'bars', draw: 'bars' },
  ]
  if (view.sketches.length) {
    summary.push({ kind: 'fixed', id: 'sketches-caption', draw: 'caption', text: words.sketches, keep: true })
    chunks(view.sketches, SKETCHES_PER_ROW).forEach((group, index) => summary.push({ kind: 'fixed', id: `sketches-${index}`, draw: 'sketches', sketches: group }))
    summary.push({ kind: 'fixed', id: 'legend', draw: 'legend' })
  }
  summary.push({ kind: 'fixed', id: 'done-caption', draw: 'caption', text: words.doneList(view.done.length), keep: true })
  if (view.done.length) summary.push(...rows('done', view.done))
  else summary.push({ kind: 'fixed', id: 'done-none', draw: 'none', text: words.noDone })
  const sections: SpecSection[] = [{ id: 'summary', specs: summary }]
  if (view.done.length) {
    sections.push({
      id: 'done',
      specs: view.done.map((card): Spec => ({ kind: 'card', id: `card-${card.no}`, card })),
    })
  }
  if (view.listed.length) {
    const lists: Spec[] = [{ kind: 'fixed', id: 'doing-caption', draw: 'caption', text: words.doingList(view.doing.length), keep: true }]
    if (view.doing.length) lists.push(...rows('doing', view.doing))
    else lists.push({ kind: 'fixed', id: 'doing-none', draw: 'none', text: words.noDoing })
    lists.push({ kind: 'fixed', id: 'listed-caption', draw: 'caption', text: words.listed(view.listed.length), keep: true }, ...rows('listed', view.listed))
    sections.push({ id: 'lists', specs: lists })
  }
  return sections
}

/** 보고 날짜 꼴 「26.11.16」(서버 services/improve_report.short_day 와 같은 꼴). 날 꼴이 아니면 그대로. */
export function shortDay(day: string): string {
  const match = /^\d{2}(\d{2})-(\d{2})-(\d{2})$/.exec(day)
  return match ? `${match[1]}.${match[2]}.${match[3]}` : day
}

/** 목록 줄 날짜 「11.20 → 12.05」 — 진행 중은 전 날짜만 「11.20 →」. */
export function spanText(before: string, after: string | null): string {
  const cut = (day: string) => shortDay(day).slice(3)
  return after ? `${cut(before)} → ${cut(after)}` : `${cut(before)} →`
}

/** 분류 id → 분류(없으면 null). */
export function categoryOf(categories: readonly ImproveCategory[], cat: number | null): ImproveCategory | null {
  return cat === null ? null : (categories.find((item) => item.id === cat) ?? null)
}

/** 보고에 쓰인 분류(분류 차례 — 범례 · 분류별 막대). 분류 없음이 쓰였으면 맨 끝 null. */
export function usedCategories(view: ImproveReportView): (ImproveCategory | null)[] {
  const used = new Set(view.listed.map((line) => line.cat))
  const known = [...view.categories].sort((a, b) => a.order - b.order).filter((item) => used.has(item.id))
  return used.has(null) ? [...known, null] : known
}

/** 대표 사진 주소(미리보기 판) — 완료 카드 차례로 전 · 후, 겹침 없이. */
export function coverPaths(view: ImproveReportView): string[] {
  const paths = new Set<string>()
  for (const card of view.done) {
    if (card.cover.before) paths.add(card.cover.before)
    if (card.cover.after) paths.add(card.cover.after)
  }
  return [...paths]
}
