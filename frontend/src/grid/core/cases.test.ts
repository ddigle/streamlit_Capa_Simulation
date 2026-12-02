// Purpose: 공용 사례 파일(tests/fixtures/edit_grid_cases.json)을 새 TS 모듈로 돌린다 — 같은 파일을 지금 손 JS 는 node 러너 (tests/test_grid_pure_cases_js.py)로, 값 다듬기 · 표시는 파이썬 쌍둥이(tests/test_edit_grid_service.py)로 읽는다.
import { describe, expect, it } from 'vitest'
import { runCase, type Pure, type PureCase } from './caseRunner.ts'
import * as changes from './changes.ts'
import * as clip from './clip.ts'
import * as equipChoice from './equip/choice.ts'
import * as equipMatch from './equip/match.ts'
import * as equipPaste from './equip/paste.ts'
import * as equipPlace from './equip/place.ts'
import * as equipPlan from './equip/plan.ts'
import * as equipSort from './equip/sort.ts'
import * as fill from './fill.ts'
import * as format from './format.ts'
import * as kinds from './kinds.ts'
import * as layout from './layout.ts'
import * as listGate from './list/gate.ts'
import * as listIme from './list/ime.ts'
import * as listMove from './list/move.ts'
import * as nav from './nav.ts'
import * as outbox from './outbox.ts'
import * as paste from './paste.ts'
import * as rect from './rect.ts'
import * as search from './search.ts'
import * as gridNav from './shared/gridNav.ts'
import * as summary from './summary.ts'
import * as view from './view.ts'
import * as width from './width.ts'

interface Fixture {
  formats: Record<string, format.Fmt>
  coerce: { raw: unknown; fmt: string; template: unknown; value: unknown; error: string | null; text: string | null }[]
  format: { value: unknown; fmt: string; text: string }[]
  kinds: Pick<Fixture, 'formats' | 'coerce' | 'format'>
  grid: { keyCount: number; values: (number | null)[][] }
  fill: { name: string; select: number[]; drag?: number[]; key?: 'down' | 'right'; plan: unknown }[]
  paste: { name: string; select: number[]; matrix: string[][]; plan: Record<string, unknown> }[]
  pure: PureCase[]
}

// 사례 파일은 frontend/ 밖(tests/fixtures)이라 Vite 의 파일 문(server.fs)을 지나지 않게 node 의 fs 로 읽는다(시험에서만). happy-dom 의
// URL 은 node fs 가 받지 않아 이 파일 경로(import.meta.filename)에서 저장소 뿌리를 센다.
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/grid/core/'))
const FIXTURE = JSON.parse(fs.readFileSync(`${repoRoot}/tests/fixtures/edit_grid_cases.json`, 'utf8')) as Fixture

// 사례의 구획 이름(지금 JS 의 `// <이름>` 표지) → 옮긴 TS 모듈. 「eg-codes」 는 64자 코드라 옮기지 않았고 DRAFT_BAD 만 changes 에 있다.
const SECTIONS: Readonly<Record<string, Pure>> = {
  'eg-codes': { DRAFT_BAD: changes.DRAFT_BAD },
  'eg-format': format,
  'eg-kinds': kinds,
  'eg-outbox': outbox,
  'eg-nav': nav,
  'eg-view': view,
  'eg-layout': layout,
  'eg-changes': changes,
  'eg-rect': rect,
  'eg-clip': clip,
  'eg-paste': paste,
  'eg-fill': fill,
  'eg-search': search,
  'eg-summary': summary,
  'eg-width': width,
  'grid-nav': gridNav,
  'grid-paste': equipPaste,
  'grid-match': equipMatch,
  'grid-plan': equipPlan,
  'grid-sort': equipSort,
  'grid-choice': equipChoice,
  'grid-place': equipPlace,
  'list-move': listMove,
  'list-ime': listIme,
  'list-gate': listGate,
}

function pureOf(sections: readonly string[]): Pure {
  const merged: Record<string, unknown> = {}
  for (const name of sections) {
    const module = SECTIONS[name]
    if (!module) throw new Error(`옮기지 않은 구획: ${name}`)
    Object.assign(merged, module)
  }
  return merged
}

describe('공용 사례 — 순수 구획(pure)', () => {
  it('사례가 있다', () => {
    expect(FIXTURE.pure.length).toBeGreaterThan(300)
  })
  it.each(FIXTURE.pure.map((item) => [item.name, item] as const))('%s', (_name, item) => {
    const results = runCase(pureOf(item.sections), item).filter(({ step }) => 'want' in step)
    expect(results.map(({ step, got }) => ({ fn: step.fn, got }))).toEqual(results.map(({ step }) => ({ fn: step.fn, got: step.want })))
  })
})

describe('공용 사례 — 값 다듬기 · 표시(파이썬 쌍둥이와 같은 표)', () => {
  it.each(FIXTURE.coerce.map((c, k) => [k, c] as const))('coerce %i', (_k, c) => {
    const got = format.parseInput(c.raw, FIXTURE.formats[c.fmt]!, c.template)
    expect([got.value, got.error, got.text]).toEqual([c.value, c.error, c.text])
  })
  it.each(FIXTURE.format.map((c, k) => [k, c] as const))('format %i', (_k, c) => {
    expect(format.formatValue(c.value, FIXTURE.formats[c.fmt]!)).toBe(c.text)
  })
  it.each(FIXTURE.kinds.coerce.map((c, k) => [k, c] as const))('kinds coerce %i', (_k, c) => {
    const got = format.parseInput(c.raw, FIXTURE.kinds.formats[c.fmt]!, c.template)
    expect([got.value, got.error, got.text]).toEqual([c.value, c.error, c.text])
  })
  it.each(FIXTURE.kinds.format.map((c, k) => [k, c] as const))('kinds format %i', (_k, c) => {
    expect(format.formatValue(c.value, FIXTURE.kinds.formats[c.fmt]!)).toBe(c.text)
  })
  it('편집기 처음 글 — percent 는 % 로', () => {
    const percent = { kind: 'percent', digits: 2 }
    expect([
      format.editText(0.9875, percent),
      format.editText(0.85, percent),
      format.editText(null, percent),
      format.editText(0.1 + 0.2, percent),
      format.editText(30, { kind: 'fixed', digits: 0 }),
      format.editText(1234.5, { kind: 'sig', digits: 6 }),
    ]).toEqual(['98.75%', '85%', '', '30%', '30', '1234.5'])
  })
})

describe('공용 사례 — 채우기 · 붙여넣기 판(서버 쌍둥이가 같은 판을 결과 표로 돌린다)', () => {
  const g = FIXTURE.grid
  const keyCount = g.keyCount
  const rows = g.values.length
  const cols = keyCount + (g.values[0]?.length ?? 0)
  const toRect = (s: number[]) => ({ r0: s[0]!, r1: s[1]!, c0: s[2]!, c1: s[3]! })
  it.each(FIXTURE.fill.map((c) => [c.name, c] as const))('fill %s', (_name, c) => {
    const got = c.key ? fill.fillByKey(toRect(c.select), c.key, keyCount) : fill.fillByHandle(toRect(c.select), { r: c.drag![0]!, c: c.drag![1]! }, keyCount)
    expect(got).toEqual(c.plan)
  })
  it.each(FIXTURE.paste.map((c) => [c.name, c] as const))('paste %s', (_name, c) => {
    const got = paste.planPaste(toRect(c.select), c.matrix, rows, cols, keyCount) as unknown as Record<string, unknown>
    const picked = Object.fromEntries(Object.keys(c.plan).map((key) => [key, got[key]]))
    expect(picked).toEqual(c.plan)
  })
})
