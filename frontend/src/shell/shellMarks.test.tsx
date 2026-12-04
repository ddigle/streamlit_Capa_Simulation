// Purpose: 바깥 틀 표지 — 화면 탭 점 · 깔때기, 변경 칩 · 판, 공정 칩 꼴, 하나 따라감 공정 칸 강조(지금 page_tabs · alert_center · process_field).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Conditions } from '../api/types.ts'
import { EMPTY_DRAFT } from '../api/scenarioMgmt.ts'
import { changesPath, chipOf, listHasEdits, type ChangeItem } from '../state/changes.ts'
import type { ScreenMark } from '../state/sharedProcess.ts'
import { decorateProcessRow, tabProcOf } from './AppShell.tsx'
import { ChangesChip, ProcessChip, processChipOf, processChipTitle, showsGo } from './HeaderChips.tsx'
import { PageTabs, type TabTexts } from './PageTabs.tsx'

afterEach(cleanup)

const TAB_TEXTS: TabTexts = {
  nav: '열린 화면',
  close: '{label} 닫기',
  pin: '{label} 고정',
  limit: '',
  moved: '',
  wip: '구현중',
  dirty: '저장·적용하지 않은 것이 있습니다',
  leave: '적용하지 않은 편집이 사라집니다 — {list}\n이 화면을 떠날까요?',
}
const PROCESS_TAB = { title: '공정 {names}', from: '{origin} 에서', absent: '{names} {particle} 이 화면에 없음' }
const ALARM = {
  changes: '이 세션의 변경',
  changes_word: '변경',
  changes_title: '이 세션에서 바꾸고 아직 저장 · 적용하지 않은 것과 가정',
  changes_aria: '변경 {n}건 — {top}',
  changes_sum: '{n}건',
  go: '그 화면으로',
  close: '닫기',
  process_word: '공정',
  process_rest: '{first} 외 {n}개',
  process_absent: '{n}개 이 화면 없음',
  process_names: '공정 {names}',
  process_from: '{origin} 에서',
  process_off: '이 화면엔 안 걸림',
  process_aria: '공정 거름 {n}개',
  process_panel: '공정 거름 {n}개',
  process_absent_row: '이 화면에 없음',
  process_pick: '공정 고르기',
  process_clear: '모든 화면에서 해제',
}
const GROUPS: [string, string][] = [
  ['lose', '화면을 떠나면 사라짐'],
  ['keep', '저장 안 함 — 새로고침에 사라짐'],
  ['assume', '가정 사용 중 — 공식과 다른 값으로 보는 중'],
]

describe('화면 탭 곁 표지', () => {
  it('저장 안 한 탭은 주황 점 · 풍선 「제목 — 꼬리」 · 읽기 글, 깔때기는 풍선 글을 싣는다', () => {
    const view = render(
      <PageTabs
        tabs={[
          { key: 'home', label: 'HOME', icon: 'home', pinned: true, implementing: false, title: 'HOME' },
          { key: 'wip_status', label: '표준 대비 재공 현황', icon: null, pinned: false, implementing: true, wipTitle: '구현 중 — 재공 실적 DB 미연결' },
          { key: 'voc', label: 'VOC', icon: null, pinned: false, implementing: false, title: 'VOC', dirty: '적어 둔 답변 2건' },
          {
            key: 'calculation_result',
            label: '산출 결과',
            icon: null,
            pinned: false,
            implementing: false,
            title: '산출 결과',
            proc: { miss: true, title: '공정 Mold — HOME 에서\nPMC 는 이 화면에 없음' },
          },
        ]}
        active="home"
        texts={TAB_TEXTS}
        onGo={() => undefined}
        onClose={() => undefined}
        onPin={() => undefined}
        onMove={() => null}
      />,
    )
    const voc = view.container.querySelector('[data-tab="voc"] [role="tab"]') as HTMLElement
    expect(voc.getAttribute('title')).toBe('VOC — 적어 둔 답변 2건')
    expect(voc.querySelector('.capa-page-tab-dot')).not.toBeNull()
    expect(voc.textContent).toContain('저장·적용하지 않은 것이 있습니다')
    const home = view.container.querySelector('[data-tab="home"] [role="tab"]') as HTMLElement
    expect(home.querySelector('.capa-page-tab-dot')).toBeNull()
    expect(view.container.querySelector('[data-tab="wip_status"] .capa-wip')?.getAttribute('title')).toBe('구현 중 — 재공 실적 DB 미연결')
    const proc = view.container.querySelector('[data-tab="calculation_result"] .capa-page-tab-proc') as HTMLElement
    expect(proc.getAttribute('data-miss')).toBe('true')
    expect(proc.getAttribute('title')).toContain('PMC 는 이 화면에 없음')
  })

  it('깔때기 풍선 — 걸린 공정 · 출처 · 없는 공정 줄(조사는 끝소리로)', () => {
    const state = { values: ['Mold', 'PMC'], origin: 'HOME', labels: { Mold: '몰드' } }
    const mark: ScreenMark = { screen: '산출 결과', drawn: true, follows: true, on: true, inside: ['Mold'], missing: ['PMC'] }
    expect(tabProcOf(mark, state, PROCESS_TAB)).toEqual({ miss: true, title: '공정 몰드 — HOME 에서\nPMC 는 이 화면에 없음' })
    expect(tabProcOf({ ...mark, on: false, missing: [] }, state, PROCESS_TAB)).toBeNull()
    expect(tabProcOf({ ...mark, drawn: false, inside: ['Mold', 'PMC'], missing: [] }, state, PROCESS_TAB)).toEqual({
      miss: false,
      title: '공정 몰드 · PMC — HOME 에서',
    })
    expect(tabProcOf(null, state, PROCESS_TAB)).toBeNull()
  })
})

const ITEMS: ChangeItem[] = [
  { group: 'keep', page: 'VOC', text: '적어 둔 답변 2건', top: 'VOC 적어 둔 답변', href: 'voc', tab: '' },
  { group: 'assume', page: '공정 Capa 상세', text: 'UPEH 가정 110%', top: 'UPEH 가정', href: 'process_capa_detail', tab: '' },
]

describe('변경 칩', () => {
  it('수 · 맨 위 글 · 가정만이면 회색, 질의는 실은 값만', () => {
    expect(chipOf(ITEMS)).toEqual({ count: 2, top: 'VOC 적어 둔 답변', onlyAssume: false })
    expect(chipOf(ITEMS.slice(1)).onlyAssume).toBe(true)
    expect(changesPath(0, 100)).toBe('/shell/changes')
    expect(changesPath(2, 92.5)).toBe('/shell/changes?kept=2&upeh=92.5')
    // Space 층 사용 초안이 있으면 있나만 싣는다(지금 change_summary 「층 사용 미저장」 · 탭 점).
    expect(changesPath(0, 100, true)).toBe('/shell/changes?floor=1')
    // HOME 설정 Past Data 대기 · 시나리오 관리 목록 고침도 있나만(지금 「Past Data 미저장」 · 「목록 미저장」 — 10차).
    expect(changesPath(0, 100, false, true, true)).toBe('/shell/changes?past=1&list=1')
  })

  it('목록 초안은 이름 · 차례 고침이 있을 때만 고침이다(연 줄 · 고른 리비전은 아님 — 지금 has_edits)', () => {
    expect(listHasEdits(EMPTY_DRAFT)).toBe(false)
    expect(listHasEdits({ ...EMPTY_DRAFT, opened: 'S1', picked: 'R1' })).toBe(false)
    expect(listHasEdits({ ...EMPTY_DRAFT, scenarios: { S1: { seen: '옛 이름', text: '새 이름' } } })).toBe(true)
    expect(listHasEdits({ ...EMPTY_DRAFT, revisions: { R1: { seen: '옛 판', text: '새 판' } } })).toBe(true)
    expect(listHasEdits({ ...EMPTY_DRAFT, order: ['S2', 'S1'] })).toBe(true)
    expect(listHasEdits(null)).toBe(false)
  })

  it('판은 묶음 머리 · 줄 · 「그 화면으로」(지금 화면이고 탭이 없으면 세우지 않음)', () => {
    const onGo = vi.fn<(href: string, tab: string) => void>()
    const view = render(<ChangesChip items={ITEMS} groups={GROUPS} texts={ALARM} here="voc" onGo={onGo} />)
    const chip = view.getByRole('button', { name: '변경 2건 — VOC 적어 둔 답변' })
    fireEvent.click(chip)
    const panel = view.container.querySelector('.capa-chip-panel') as HTMLElement
    expect(panel.textContent).toContain('저장 안 함 — 새로고침에 사라짐')
    expect(panel.textContent).toContain('가정 사용 중')
    const go = panel.querySelectorAll('[data-key="capa-changes-go"]')
    expect(go).toHaveLength(1)
    fireEvent.click(go[0] as Element)
    expect(onGo).toHaveBeenCalledWith('process_capa_detail', '')
    expect(showsGo('voc', 'Summary', 'voc')).toBe(true)
    expect(showsGo(null, '', 'voc')).toBe(false)
  })

  it('바뀐 것이 없으면 서지 않는다', () => {
    const view = render(<ChangesChip items={[]} groups={GROUPS} texts={ALARM} here="home" onGo={() => undefined} />)
    expect(view.container.querySelector('.capa-chip')).toBeNull()
  })
})

describe('공정 칩', () => {
  it('첫 이름 「외 n개」 · 없는 공정 · 풍선, 판의 「모든 화면에서 해제」', () => {
    const chip = processChipOf({
      ordered: ['Mold', 'Saw', 'PMC'],
      labelOf: (value) => (value === 'Mold' ? '몰드' : value),
      origin: 'HOME',
      on: true,
      follows: true,
      missing: ['PMC'],
      rest: ALARM.process_rest,
    })
    expect(chip).toMatchObject({ count: 3, top: '몰드 외 2개', absent: 1 })
    expect(processChipTitle(chip!, ALARM)).toBe('공정 몰드 · Saw · PMC — HOME 에서 · 1개 이 화면 없음')
    const onClear = vi.fn<() => void>()
    const view = render(<ProcessChip chip={chip} texts={ALARM} onClear={onClear} />)
    fireEvent.click(view.getByRole('button', { name: /공정 거름 3개/ }))
    const panel = view.container.querySelector('.capa-chip-panel') as HTMLElement
    expect(panel.textContent).toContain('이 화면에 없음')
    expect(panel.querySelector('[data-key="capa-process-chip-pick"]')).toBeNull()
    fireEvent.click(panel.querySelector('[data-key="capa-process-chip-clear"]') as Element)
    expect(onClear).toHaveBeenCalled()
    expect(processChipOf({ ordered: [], labelOf: String, origin: '', on: false, follows: false, missing: [], rest: '' })).toBeNull()
  })
})

describe('하나 따라감 공정 칸', () => {
  const conditions: Conditions = {
    items: [],
    selected: [202601, 202612],
    rows: [{ slug: 'process', name: '공정', status: null, value: '몰드', icon: 'account_tree', pending: false }],
  }
  it('따라 연 공정이면 강조 · 다른 화면 출처, 아니면 강조 없음', () => {
    const state = {
      values: ['Mold'],
      origin: 'HOME',
      drawn: { '공정 Capa 상세': { mode: 'single' as const, options: ['Saw', 'Mold'], selected: 'Mold' } },
      followed: { '공정 Capa 상세': 'Mold' },
    }
    const row = decorateProcessRow(conditions, 'process_capa_detail', state, '{origin} 에서')?.rows[0]
    expect(row).toMatchObject({ accent: true, status: { text: 'HOME 에서' }, icon: 'filter_alt' })
    const other = decorateProcessRow(conditions, 'process_capa_detail', { ...state, followed: {} }, '{origin} 에서')?.rows[0]
    expect(other).toMatchObject({ accent: false, status: null })
    expect(decorateProcessRow(conditions, 'calculation_result', state, '{origin} 에서')).toBe(conditions)
  })
})
