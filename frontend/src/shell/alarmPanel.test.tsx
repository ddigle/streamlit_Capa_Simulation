// Purpose: Alarm 판 — 지금 alert_center 판의 단계 · 화면 거르기 · 닫힌 것 숨김 · 모두 읽음과 읽음 규칙(보인 줄만 · 거르기만 바꾸면 그대로)을 맞춘다(T8).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore, alarmPages, visibleRows, NO_FILTER, type AlarmRow } from '../state/alerts.ts'
import { AlarmPanel } from './AlertCenter.tsx'

const LEVELS = { info: '알림', check: '확인 필요', action: '조치 필요', error: '오류' }
// 지금 alert_center.TEXT 의 그 글(껍데기 목록이 싣는 것).
const TEXTS = {
  panel: '알림',
  alarm_title: '알림 모아 보기',
  summary: '안 읽음 {unread} · 전체 {total}',
  read_all: '모두 읽음',
  close: '닫기',
  all: '전체',
  all_pages: '모든 화면',
  level_filter: '단계 거르기',
  page_filter: '화면 거르기',
  hide_resolved: '닫힌 것 숨김',
  empty: '고른 조건의 알림이 없습니다.',
  none: '아직 알림이 없습니다.',
  open: '지금도 있음',
  resolved: '해소 {time}',
  go: '그 화면으로',
}

const event = (code: string, level: AlertNote['level'], page: string): AlertNote => ({ code, kind: 'event', level, short: `${code} 글`, full: `${code} 글`, page, href: '' })
const state = (code: string, page: string, active = true): AlertNote => ({
  code,
  kind: 'state',
  level: 'check',
  short: `${code} 상태`,
  full: `${code} 상태`,
  page,
  href: '',
  scope: 's',
  fp: active ? 'fp' : '',
  active,
})

function seed(): void {
  const at = (n: number) => 1_000_000 + n * 60_000
  alertsStore.getState().ingest([event('DEMO-05', 'info', 'HOME')], { title: '', href: '' }, at(0))
  alertsStore.getState().ingest([event('DEMO-04', 'error', '필요 단축 일정')], { title: '', href: '' }, at(1))
  alertsStore.getState().ingest([state('DEMO-03', '가용설비 현황')], { title: '', href: '' }, at(2))
  alertsStore.getState().ingest([state('DEMO-03', '가용설비 현황', false)], { title: '', href: '' }, at(2) + 30_000)
  alertsStore.getState().ingest([state('DEMO-02', '필요 단축 일정')], { title: '', href: '' }, at(3))
  alertsStore.getState().ingest([event('DEMO-01', 'action', 'HOME')], { title: '', href: '' }, at(4))
  alertsStore.getState().ingest([event('DEMO-01', 'action', 'HOME')], { title: '', href: '' }, at(4) + 1000)
}

function panel(open = true, onClose: (refocus: boolean) => void = () => {}) {
  return <AlarmPanel open={open} onClose={onClose} onGo={() => {}} levels={LEVELS} texts={TEXTS} />
}

const codes = (root: HTMLElement) => [...root.querySelectorAll('.capa-alarm-row')].map((row) => row.getAttribute('data-code'))
const summary = (root: HTMLElement) => root.querySelector('.capa-alarm-head > span')?.textContent
const unread = () => alertsStore.getState().rows.filter((row) => !row.read).map((row) => row.code)

beforeEach(() => {
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {}, rev: 0 }))
})

afterEach(() => cleanup())

describe('Alarm 판 거르기 줄 — 지금 alert_center buildAlarmPanel 과 같은 자리 · 글', () => {
  it('머리는 제목 · 안 읽음 수 · 빈 칸 · 모두 읽음 · 「×」(이름 「닫기」), 그 아래 단계 조각(전체 + 단계 넷) · 화면 고르기(모든 화면 + 줄의 화면, 새 줄 차례) · 닫힌 것 숨김', () => {
    seed()
    const view = render(panel())
    const head = view.container.querySelector('.capa-alarm-head')
    expect([...(head?.children ?? [])].map((node) => [node.tagName, node.textContent])).toEqual([
      ['H2', '알림'],
      ['SPAN', '안 읽음 5 · 전체 5'],
      ['SPAN', ''],
      ['BUTTON', '모두 읽음'],
      ['BUTTON', '×'],
    ])
    expect(head?.querySelector('.capa-alarm-x')?.getAttribute('aria-label')).toBe('닫기')
    // 판은 모달이 아닌 대화상자 — 이름은 판 제목(지금 .panel.alarms role dialog · aria-label 「알림」).
    const section = view.getByTestId('capa-alarm-panel')
    expect([section.tagName, section.hasAttribute('open'), section.getAttribute('aria-label'), section.tabIndex]).toEqual(['DIALOG', true, '알림', -1])
    const seg = view.container.querySelector('.capa-alarm-seg')
    expect(seg?.getAttribute('aria-label')).toBe('단계 거르기')
    expect([...(seg?.querySelectorAll('button') ?? [])].map((button) => [button.textContent, button.getAttribute('aria-pressed')])).toEqual([
      ['전체', 'true'],
      ['알림', 'false'],
      ['확인 필요', 'false'],
      ['조치 필요', 'false'],
      ['오류', 'false'],
    ])
    const select = view.container.querySelector('.capa-alarm-filters select') as HTMLSelectElement
    expect(select.getAttribute('aria-label')).toBe('화면 거르기')
    expect([...select.options].map((option) => [option.textContent, option.value])).toEqual([
      ['모든 화면', ''],
      ['HOME', 'HOME'],
      ['필요 단축 일정', '필요 단축 일정'],
      ['가용설비 현황', '가용설비 현황'],
    ])
    expect(view.container.querySelector('.capa-alarm-filters label')?.textContent).toBe(' 닫힌 것 숨김')
    // 줄은 마지막 시각이 늦은 것부터, 같은 사건이 거듭 난 줄은 시각 곁에 「· ×n」.
    expect(codes(view.container)).toEqual(['DEMO-01', 'DEMO-02', 'DEMO-03', 'DEMO-04', 'DEMO-05'])
    expect(view.container.querySelector('[data-code="DEMO-01"] .capa-alarm-time')?.textContent).toMatch(/ · ×2$/)
  })

  it('단계 · 화면 거르기와 닫힌 것 숨김은 함께 걸리고, 다 가리면 「고른 조건의 알림이 없습니다.」', () => {
    seed()
    const view = render(panel())
    fireEvent.click(view.getByText('확인 필요', { selector: '.capa-alarm-seg button' }))
    expect(codes(view.container)).toEqual(['DEMO-02', 'DEMO-03'])
    fireEvent.click(view.getByRole('checkbox'))
    expect(codes(view.container)).toEqual(['DEMO-02'])
    fireEvent.change(view.container.querySelector('.capa-alarm-filters select') as HTMLSelectElement, { target: { value: 'HOME' } })
    expect(codes(view.container)).toEqual([])
    expect(view.container.querySelector('.capa-alarm-empty')?.textContent).toBe('고른 조건의 알림이 없습니다.')
    fireEvent.click(view.getByText('전체', { selector: '.capa-alarm-seg button' }))
    expect(codes(view.container)).toEqual(['DEMO-01', 'DEMO-05'])
  })

  it('줄이 없으면 「아직 알림이 없습니다.」', () => {
    const view = render(panel())
    expect(view.container.querySelector('.capa-alarm-empty')?.textContent).toBe('아직 알림이 없습니다.')
  })

  it('거르기는 판을 닫았다 열어도 남는다', () => {
    seed()
    const view = render(panel())
    fireEvent.click(view.getByText('오류', { selector: '.capa-alarm-seg button' }))
    view.rerender(panel(false))
    view.rerender(panel(true))
    expect(codes(view.container)).toEqual(['DEMO-04'])
  })
})

describe('읽음 — 지금 markRead(열 때 · 열린 동안 줄이 들어올 때 거르기에 보이는 줄만) · 모두 읽음', () => {
  it('열면 보이는 줄만 읽음이고 머리 수는 그린 때의 수다 — 거르기만 바꾸면 읽음으로 바꾸지 않고, 모두 읽음은 가려진 줄까지', () => {
    seed()
    const view = render(panel(false))
    view.rerender(panel(true))
    expect(summary(view.container)).toBe('안 읽음 5 · 전체 5')
    expect(unread()).toEqual([])
    // 오류만 보이게 둔 채 닫고, 확인 필요 줄이 새로 들어온다.
    fireEvent.click(view.getByText('오류', { selector: '.capa-alarm-seg button' }))
    expect(summary(view.container)).toBe('안 읽음 0 · 전체 5')
    view.rerender(panel(false))
    act(() => alertsStore.getState().ingest([state('RS-05', '필요 단축 일정')], { title: '', href: '' }, 2_000_000))
    view.rerender(panel(true))
    expect(summary(view.container)).toBe('안 읽음 1 · 전체 6')
    expect(unread()).toEqual(['RS-05'])
    // 거르기를 바꿔 그 줄이 보여도 읽음으로 바꾸지 않는다(다음 줄이 들어오거나 다시 열 때까지).
    fireEvent.click(view.getByText('전체', { selector: '.capa-alarm-seg button' }))
    expect(unread()).toEqual(['RS-05'])
    fireEvent.click(view.getByText('오류', { selector: '.capa-alarm-seg button' }))
    fireEvent.click(view.getByText('모두 읽음'))
    expect(unread()).toEqual([])
    expect(summary(view.container)).toBe('안 읽음 0 · 전체 6')
  })

  it('열린 동안 줄이 들어오면 그때 보이는 줄을 읽음으로 바꾼다(머리 수는 그린 때의 수)', () => {
    seed()
    const view = render(panel(true))
    fireEvent.click(view.getByText('확인 필요', { selector: '.capa-alarm-seg button' }))
    act(() =>
      alertsStore.getState().ingest([state('RS-07', '필요 단축 일정'), event('RS-08', 'info', '필요 단축 일정')], { title: '', href: '' }, 2_000_000),
    )
    expect(summary(view.container)).toBe('안 읽음 2 · 전체 7')
    expect(unread()).toEqual(['RS-08'])
  })
})

describe('거르기 순수 함수 — 지금 visibleRows · paintList 의 화면 목록', () => {
  const row = (id: string, at: number, extra: Partial<AlarmRow> = {}): AlarmRow =>
    ({ id, code: id, kind: 'event', level: 'info', short: id, full: id, page: 'A', at, resolvedAt: null, read: false, ...extra }) as AlarmRow

  it('같은 시각이면 나중에 들어온 줄이 먼저 · 닫힌 것은 상태 알림 줄만', () => {
    const rows = [row('a', 5), row('b', 5), row('c', 3, { kind: 'state', resolvedAt: 4 }), row('d', 2, { resolvedAt: 9 })]
    expect(visibleRows(rows, NO_FILTER).map((item) => item.id)).toEqual(['b', 'a', 'c', 'd'])
    expect(visibleRows(rows, { ...NO_FILTER, hideResolved: true }).map((item) => item.id)).toEqual(['b', 'a', 'd'])
  })

  it('화면 목록은 새 줄의 화면부터, 빈 화면은 뺀다', () => {
    expect(alarmPages([row('a', 1, { page: 'X' }), row('b', 2, { page: '' }), row('c', 3, { page: 'Y' }), row('d', 4, { page: 'X' })])).toEqual(['X', 'Y'])
  })
})

describe('Alarm 판 닫기 — 지금 alert_center closePanel(C, refocus)', () => {
  it('열면 판에 초점, 「×」 · Esc 는 초점을 돌리며 닫고 판 밖 누름은 닫기만 한다(Alarm 단추 누름은 판 밖이 아님)', () => {
    seed()
    const closed: boolean[] = []
    const button = document.createElement('button')
    button.dataset.key = 'alert_center_alarm'
    document.body.append(button)
    try {
      const view = render(panel(true, (refocus) => closed.push(refocus)))
      expect(document.activeElement).toBe(view.getByTestId('capa-alarm-panel'))
      fireEvent.click(view.container.querySelector('.capa-alarm-x') as HTMLElement)
      fireEvent.keyDown(document, { key: 'Escape' })
      fireEvent.pointerDown(button)
      fireEvent.pointerDown(view.getByTestId('capa-alarm-panel'))
      fireEvent.pointerDown(document.body)
      expect(closed).toEqual([true, true, false])
    } finally {
      button.remove()
    }
  })

  it('판 끝을 넘는 Tab — 마지막 칸 다음 Tab · 첫 칸 앞 Shift+Tab 은 닫고 초점을 돌린다(지금 panelTabExit)', async () => {
    const { panelTabExit } = await import('./AlertCenter.tsx')
    expect([panelTabExit(3, 2, false), panelTabExit(3, 1, false), panelTabExit(0, -1, false)]).toEqual(['next', null, 'next'])
    expect([panelTabExit(3, 0, true), panelTabExit(3, -1, true), panelTabExit(3, 2, true)]).toEqual(['back', 'back', null])
  })
})

describe('Alarm 줄 꼴 — 지금 alert_center paintList 의 li.item', () => {
  const TABLE = {
    title: 'DEMO 제외 목록',
    columns: ['공정', '값'],
    rows: [
      ['DEMO-A', 1.234567],
      ['DEMO-B', 2],
      ['DEMO-C', null],
    ],
    total: 3,
    file: 'demo.csv',
    shown: {},
    help: { 값: '대당 값' },
  }
  const texts = { ...TEXTS, table_open: '{title} 보기', table_rows: '{n}행', table_rows_clipped: '앞 {n}건 · 전체 {total}건', table_csv: 'CSV 내려받기' }

  it('윗줄은 단계 글자 · 전문(풍선에 전문), 아랫줄은 화면 · 시각 · 상태 표지 · 글 단추 — 지금 화면을 가리키는 줄은 탭이 있을 때만 「그 화면으로」', () => {
    const long = '전문 '.repeat(40).trim()
    act(() => {
      alertsStore.getState().ingest([{ code: 'DEMO-01', kind: 'event', level: 'action', short: '짧은 글', full: long, page: 'HOME', href: '' }], { title: '', href: '' }, 1_000_000)
      alertsStore.getState().ingest([{ ...state('DEMO-02', '필요 단축 일정'), href: 'required_shortening', tab: '진척' }], { title: '', href: '' }, 1_060_000)
      alertsStore.getState().ingest([{ ...event('DEMO-04', 'error', '필요 단축 일정'), href: 'required_shortening', tables: [TABLE] }], { title: '', href: '' }, 1_120_000)
    })
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={texts} here="required_shortening" />)
    const row = (code: string) => view.container.querySelector(`.capa-alarm-row[data-code="${code}"]`) as HTMLElement
    const line = row('DEMO-01').querySelector('.capa-alarm-line')
    expect([...(line?.children ?? [])].map((node) => node.className)).toEqual(['capa-level', 'capa-alarm-tx'])
    expect(line?.querySelector('.capa-alarm-tx')?.textContent).toBe(long)
    expect(line?.querySelector('.capa-alarm-tx')?.getAttribute('title')).toBe(long)
    const meta = (code: string) => [...(row(code).querySelector('.capa-alarm-meta')?.children ?? [])].map((node) => node.textContent)
    // HOME 줄(주소 빈 글)은 지금 화면이 아니어서 「그 화면으로」 가 선다 · 탭 있는 같은 화면 줄도 선다 · 같은 화면 · 탭 없음은 서지 않는다.
    expect(meta('DEMO-01')).toEqual(['HOME', expect.stringMatching(/^\d\d:\d\d$/), '그 화면으로'])
    expect(meta('DEMO-02')).toEqual(['필요 단축 일정 › 진척', expect.stringMatching(/^\d\d:\d\d$/), '지금도 있음', '그 화면으로'])
    expect(meta('DEMO-04')).toEqual(['필요 단축 일정', expect.stringMatching(/^\d\d:\d\d$/), 'DEMO 제외 목록 보기'])
    expect(row('DEMO-02').querySelector('.capa-alarm-state')?.hasAttribute('data-open')).toBe(true)
    // 글 단추는 모두 .capa-alarm-link(테두리 없는 강조색 글) — 판 안에 공용 단추(capa-button)는 없다.
    expect(view.container.querySelectorAll('.capa-alarm-panel .capa-button')).toHaveLength(0)
    // 표 보기 — 머리(이름 · 행 수 · CSV 글 단추)와 표(수는 넷째 자리까지, 풀이 있는 열 머리는 풍선).
    const toggle = [...row('DEMO-04').querySelectorAll('button')].find((button) => button.textContent === 'DEMO 제외 목록 보기') as HTMLElement
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(toggle)
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    const box = row('DEMO-04').querySelector('.capa-alarm-tablebox')
    expect([...(box?.querySelector('.capa-alarm-thead')?.children ?? [])].map((node) => node.textContent)).toEqual(['DEMO 제외 목록', '3행', '', 'CSV 내려받기'])
    expect([...(box?.querySelectorAll('th') ?? [])].map((node) => [node.textContent, node.getAttribute('title')])).toEqual([
      ['공정', null],
      ['값', '대당 값'],
    ])
    expect([...(box?.querySelectorAll('tbody tr') ?? [])].map((tr) => [...tr.children].map((td) => td.textContent))).toEqual([
      ['DEMO-A', '1.2346'],
      ['DEMO-B', '2'],
      ['DEMO-C', ''],
    ])
  })

  it('표 CSV 는 지금 tableCsv 꼴(머리 줄 + 행, 줄 끝 CRLF, 쉼표 · 따옴표 · 줄바꿈 칸은 따옴표)', async () => {
    const { tableCsv } = await import('./AlertCenter.tsx')
    expect(tableCsv({ ...TABLE, rows: [['a,b', 'x"y'], ['줄\n바꿈', null]] })).toBe('공정,값\r\n"a,b","x""y"\r\n"줄\n바꿈",')
  })

  it('줄이 없으면 목록 안 한 줄로 빈 글이 선다', () => {
    const view = render(panel())
    expect(view.container.querySelector('.capa-alarm-list > li.capa-alarm-empty')?.textContent).toBe('아직 알림이 없습니다.')
  })
})
