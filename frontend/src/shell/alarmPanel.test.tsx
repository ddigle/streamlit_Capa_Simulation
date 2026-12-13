// Purpose: Alarm 판 — 지금 alert_center 판의 단계 · 화면 거르기 · 닫힌 것 숨김 · 모두 읽음과 읽음 규칙(보인 줄만 · 거르기만 바꾸면 그대로)을 맞춘다(T8) · 공정 거르기(개편 views-14) · 알림창 읽기 구역 aria-atomic(X6).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote, AlertTable } from '../api/types.ts'
import { alertsStore, alarmPages, visibleRows, NO_FILTER, type AlarmRow, type ProcessNote } from '../state/alerts.ts'
import { AlarmPanel, AlertToasts } from './AlertCenter.tsx'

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
    // 글자 언어는 판이 따로 달지 않고 문서(index.html en — 지금 알림 칸 문서와 같음)를 따른다.
    expect(section.hasAttribute('lang')).toBe(false)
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

  it('같은 시각이면 나중에 들어온 줄이 먼저 · 닫힌 것은 닫힌 상태 알림 줄과 풀린 것으로 걷은 사건 줄(알림 칸 settle — D6-BULK ② 나)', () => {
    const rows = [row('a', 5), row('b', 5), row('c', 3, { kind: 'state', resolvedAt: 4 }), row('d', 2, { resolvedAt: 9 })]
    expect(visibleRows(rows, NO_FILTER).map((item) => item.id)).toEqual(['b', 'a', 'c', 'd'])
    expect(visibleRows(rows, { ...NO_FILTER, hideResolved: true }).map((item) => item.id)).toEqual(['b', 'a'])
  })

  it('풀린 것으로 걷은 사건 줄은 아랫줄에 「해소 hh:mm」 을 달고, 열린 사건 줄은 상태 표지가 없다', () => {
    act(() => {
      alertsStore.getState().ingest([event('EQ-25', 'check', 'Space 현황'), event('DEMO-01', 'action', 'HOME')], { title: '', href: '' }, 1_000_000)
      alertsStore.getState().settle(['EQ-25\u0000EQ-25 글'], 1_060_000)
    })
    const view = render(panel())
    const mark = (code: string) => view.baseElement.querySelector(`.capa-alarm-row[data-code="${code}"] .capa-alarm-state`)
    expect(mark('EQ-25')?.textContent).toMatch(/^해소 \d{2}:\d{2}$/)
    expect(mark('EQ-25')?.hasAttribute('data-open')).toBe(false)
    expect(mark('DEMO-01')).toBeNull()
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

describe('Alarm 줄 「로그」 — 지금 alert_center logPairs · copyLog', () => {
  const LOG_TEXTS = {
    ...TEXTS,
    log: '로그',
    kind_event: '사건 알림',
    kind_state: '상태 알림(바뀔 때만)',
    log_code: '코드',
    log_first: '처음',
    log_last: '마지막',
    log_times: '{n}번',
    log_page: '화면',
    log_cause: '계기',
    log_scope: '범위',
    log_resolved: '해소',
    log_scope_moved: '범위 바뀜',
    log_content_moved: '내용 바뀜',
    log_detail: '원본 오류',
    log_full: '전문',
    log_table: '딸린 표',
    log_table_value: '{title} {n}행 — 복사에 넣지 않음(「CSV 내려받기」)',
    log_table_value_clipped: '{title} 앞 {n}건 · 전체 {total}건 — 복사에 넣지 않음(CSV 단추)',
    log_copy: '복사',
    log_copy_title: '이 줄의 로그를 글로 복사',
    log_copied: '복사했습니다',
    log_copy_manual: 'Ctrl+C 로 복사하세요',
    resolved_gone: '조건이 사라짐',
    not_yet: '아직',
    cause_new: '조건이 처음 보임',
    cause_change: '내용이 바뀜',
    cause_event: '동작 결과',
  }
  const at = new Date(2026, 11, 4, 9, 5, 7).getTime()

  function seedLog(): void {
    act(() => {
      const ingest = alertsStore.getState().ingest
      ingest([{ code: 'DEMO-01', kind: 'event', level: 'action', short: '짧은 글', full: '전문 글', page: 'HOME', href: '', cause: '「저장」 누름', detail: 'ValueError: 원본' }], { title: '', href: '' }, at)
      ingest([{ code: 'DEMO-01', kind: 'event', level: 'action', short: '짧은 글', full: '전문 글', page: 'HOME', href: '', cause: '「저장」 누름', detail: 'ValueError: 원본' }], { title: '', href: '' }, at + 2000)
      ingest([{ ...state('DEMO-02', '필요 단축 일정'), scope_label: 'S1 · 26.01 ~ 26.06' }], { title: '', href: '' }, at + 3000)
      ingest([{ ...state('DEMO-02', '필요 단축 일정'), scope_label: 'S1 · 26.01 ~ 26.06', fp: 'fp2' }], { title: '', href: '' }, at + 4000)
      ingest([event('DEMO-05', 'info', 'HOME')], { title: '', href: '' }, at + 5000)
    })
  }

  it('안내 줄 말고는 「로그」 글 단추가 서고, 펼치면 전문을 끝까지 보이며 짝 목록(코드 · 처음 · 마지막 · 화면 · 계기 · 범위 · 해소 · 원본 오류)이 선다', () => {
    seedLog()
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={LOG_TEXTS} />)
    const rows = [...view.container.querySelectorAll('.capa-alarm-row')] as HTMLElement[]
    const logButton = (row: HTMLElement) => [...row.querySelectorAll('button')].find((button) => button.textContent === '로그')
    expect(rows.map((row) => [row.dataset.code, Boolean(logButton(row))])).toEqual([
      ['DEMO-05', false],
      ['DEMO-02', true],
      ['DEMO-02', true],
      ['DEMO-01', true],
    ])
    const pairs = (row: HTMLElement) => [...row.querySelectorAll('.capa-alarm-logbox dt')].map((dt) => [dt.textContent, dt.nextElementSibling?.textContent])
    const eventRow = rows[3] as HTMLElement
    fireEvent.click(logButton(eventRow) as HTMLElement)
    expect(eventRow.hasAttribute('data-logopen')).toBe(true)
    expect(logButton(eventRow)?.getAttribute('aria-expanded')).toBe('true')
    expect(pairs(eventRow)).toEqual([
      ['코드', 'DEMO-01 · 조치 필요 · 사건 알림'],
      ['처음', '09:05:07'],
      ['마지막', '09:05:09 (2번)'],
      ['화면', 'HOME'],
      ['계기', '「저장」 누름'],
      ['원본 오류', 'ValueError: 원본'],
    ])
    // 상태 줄 — 새 지문으로 선 줄의 계기는 「내용이 바뀜」, 앞 줄은 「내용 바뀜」 시각, 열린 줄은 해소 「아직」.
    fireEvent.click(logButton(rows[1] as HTMLElement) as HTMLElement)
    fireEvent.click(logButton(rows[2] as HTMLElement) as HTMLElement)
    expect(pairs(rows[1] as HTMLElement).slice(4)).toEqual([
      ['계기', '내용이 바뀜'],
      ['범위', 'S1 · 26.01 ~ 26.06'],
      ['해소', '아직'],
    ])
    expect(pairs(rows[2] as HTMLElement).slice(4)).toEqual([
      ['계기', '조건이 처음 보임'],
      ['범위', 'S1 · 26.01 ~ 26.06'],
      ['내용 바뀜', '09:05'],
    ])
    // 다시 누르면 접힌다.
    fireEvent.click(logButton(eventRow) as HTMLElement)
    expect(eventRow.querySelector('.capa-alarm-logbox')).toBeNull()
  })

  it('「복사」 는 클립보드에 날짜 붙은 시각 · 전문을 넣고 「복사했습니다」, 막히면 고른 글 칸을 세우고 Ctrl+C 를 청한다', async () => {
    seedLog()
    const written: string[] = []
    const clip = { writeText: (text: string) => (written.push(text), Promise.resolve()) }
    Object.defineProperty(window.navigator, 'clipboard', { value: clip, configurable: true })
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    try {
      const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={LOG_TEXTS} />)
      const eventRow = view.container.querySelector('.capa-alarm-row[data-code="DEMO-01"]') as HTMLElement
      fireEvent.click([...eventRow.querySelectorAll('button')].find((button) => button.textContent === '로그') as HTMLElement)
      const copy = [...eventRow.querySelectorAll('.capa-alarm-logbox button')].find((button) => button.textContent === '복사') as HTMLElement
      expect(copy.getAttribute('title')).toBe('이 줄의 로그를 글로 복사')
      await act(async () => {
        fireEvent.click(copy)
        await Promise.resolve()
      })
      expect(written[0]).toBe(
        [
          '코드: DEMO-01 · 조치 필요 · 사건 알림',
          '처음: 2026-12-04 09:05:07',
          '마지막: 2026-12-04 09:05:09 (2번)',
          '화면: HOME',
          '계기: 「저장」 누름',
          '원본 오류: ValueError: 원본',
          '전문: 전문 글',
        ].join('\n'),
      )
      expect(eventRow.querySelector('.capa-alarm-copystate')?.textContent).toBe('복사했습니다')
      Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
      fireEvent.click(copy)
      expect(eventRow.querySelector('.capa-alarm-copystate')?.textContent).toBe('Ctrl+C 로 복사하세요')
      const area = eventRow.querySelector('textarea.capa-alarm-copyarea') as HTMLTextAreaElement
      expect([area.readOnly, area.value.split('\n')[0]]).toEqual([true, '코드: DEMO-01 · 조치 필요 · 사건 알림'])
    } finally {
      Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
    }
  })

  it('복사 글은 빈 값을 빼고 여러 줄 값은 두 칸 들여 잇는다(지금 copyText)', async () => {
    const { copyText } = await import('./AlertCenter.tsx')
    expect(copyText([['코드', 'X'], ['빈 칸', ''], ['원본 오류', '첫 줄\r\n둘째 줄']])).toBe('코드: X\n원본 오류:\n  첫 줄\n  둘째 줄')
  })
})

describe('안 읽음 띠 — 지금 alert_center .item.unread(판을 그린 때 안 읽던 줄)', () => {
  it('열면 안 읽던 줄에 띠가 서고 판이 열린 동안 남으며, 모두 읽음 · 닫았다 다시 열기에 걷히고 새로 들어온 줄만 다시 선다', () => {
    seed()
    act(() => alertsStore.getState().markRead([alertsStore.getState().rows[0]?.id ?? '']))
    const view = render(panel())
    const banded = () => [...view.container.querySelectorAll('.capa-alarm-row[data-unread]')].map((row) => row.getAttribute('data-code'))
    expect(banded()).toEqual(['DEMO-01', 'DEMO-02', 'DEMO-03', 'DEMO-04'])
    // 판을 연 효과가 보인 줄을 읽음으로 바꿔도 띠는 남는다(무엇이 새것이었는지 보인다).
    expect(unread()).toEqual([])
    expect(banded()).toEqual(['DEMO-01', 'DEMO-02', 'DEMO-03', 'DEMO-04'])
    view.rerender(panel(false))
    view.rerender(panel())
    expect(banded()).toEqual([])
    act(() => alertsStore.getState().ingest([event('DEMO-06', 'error', 'HOME')], { title: '', href: '' }, 2_000_000))
    expect(banded()).toEqual(['DEMO-06'])
    fireEvent.click(view.getByText('모두 읽음'))
    expect(banded()).toEqual([])
  })
})

describe('「정본 아님」 표지 — 지금 openAlarmAt', () => {
  it('누른 차례가 오면 거르기를 풀고 그 코드의 가장 새 줄로 굴려 1.6초 빛낸다', () => {
    vi.useFakeTimers()
    try {
      act(() => {
        const ingest = alertsStore.getState().ingest
        ingest([{ ...state('SY-01', ''), level: 'action', fp: 'a' }], { title: '', href: '' }, 1_000_000)
        ingest([{ ...state('SY-01', ''), level: 'action', fp: 'b' }], { title: '', href: '' }, 1_060_000)
        ingest([event('DEMO-04', 'error', 'HOME')], { title: '', href: '' }, 1_120_000)
      })
      const scrolled: string[] = []
      const original = HTMLElement.prototype.scrollIntoView
      HTMLElement.prototype.scrollIntoView = function (this: HTMLElement) {
        scrolled.push(this.getAttribute('data-code') ?? '')
      }
      try {
        const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} />)
        fireEvent.click(view.getByText('오류', { selector: '.capa-alarm-seg button' }))
        expect(codes(view.container)).toEqual(['DEMO-04'])
        view.rerender(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} focus={{ code: 'SY-01', serial: 1 }} />)
        expect(codes(view.container)).toEqual(['DEMO-04', 'SY-01', 'SY-01'])
        const flashed = [...view.container.querySelectorAll('.capa-alarm-row.is-flash')]
        expect(flashed).toHaveLength(1)
        expect(flashed[0]).toBe(view.container.querySelectorAll('.capa-alarm-row[data-code="SY-01"]')[0])
        expect(scrolled).toEqual(['SY-01'])
        act(() => vi.advanceTimersByTime(1600))
        expect(view.container.querySelectorAll('.capa-alarm-row.is-flash')).toHaveLength(0)
      } finally {
        HTMLElement.prototype.scrollIntoView = original
      }
    } finally {
      vi.useRealTimers()
    }
  })

  it('판이 거른 채 열려 있어도 표지가 거르기를 풀면 새로 보인 줄을 읽음으로 바꾼다(지금 openAlarmAt 의 paintList 뒤 markRead)', () => {
    act(() => {
      const ingest = alertsStore.getState().ingest
      ingest([event('DEMO-04', 'error', 'HOME')], { title: '', href: '' }, 1_000_000)
    })
    const view = render(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} />)
    fireEvent.click(view.getByText('오류', { selector: '.capa-alarm-seg button' }))
    act(() => alertsStore.getState().ingest([{ ...state('SY-01', ''), level: 'action', fp: 'a' }], { title: '', href: '' }, 1_060_000))
    // 거른 동안 들어온 줄은 보이지 않아 안 읽음으로 남는다.
    expect(unread()).toEqual(['SY-01'])
    view.rerender(<AlarmPanel open onClose={() => {}} onGo={() => {}} levels={LEVELS} texts={TEXTS} focus={{ code: 'SY-01', serial: 1 }} />)
    expect(unread()).toEqual([])
    // 띠는 그린 때 안 읽던 줄 — 표지가 풀어 새로 보인 줄에 선다.
    expect([...view.container.querySelectorAll('.capa-alarm-row[data-unread]')].map((row) => row.getAttribute('data-code'))).toEqual(['SY-01'])
  })

  it('표지는 공정 칩 다음 · 변경 칩 앞 툴바 자리, 오류 색 네모 · 구름 끊김 아이콘 · 글 「정본 아님」 · 풍선 · 이름, 누르면 openAlarmAt', async () => {
    const { HeaderBand } = await import('./HeaderBand.tsx')
    const { QueryClient, QueryClientProvider } = await import('@tanstack/react-query')
    const client = new QueryClient()
    const wrapper = ({ children }: { children: React.ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>
    const pressed: string[] = []
    const view = render(
      <HeaderBand
        lines={undefined}
        alarm={{ label: 'Alarm', aria: 'Alarm', unread: 0 }}
        processChip={<span className="w9-process" />}
        changesChip={<span className="w9-changes" />}
        canon={{ label: '정본 아님', title: '정본이 아닌 데이터 — 여기 저장은 다음 배포에 사라짐 · 누르면 Alarm' }}
        onCanon={() => pressed.push('canon')}
        theme="light"
        guide
        onGuide={() => {}}
        onAlarm={() => {}}
        onTheme={() => {}}
        onSidebar={() => {}}
      />,
      { wrapper },
    )
    const bar = view.container.querySelector('[role=toolbar]') as HTMLElement
    expect([...bar.children].map((node) => node.className.split(' ')[0])).toEqual(['w9-process', 'capa-canon-mark', 'w9-changes', 'capa-button', 'capa-button', 'capa-button', 'capa-button'])
    const mark = bar.querySelector('.capa-canon-mark') as HTMLElement
    expect([mark.textContent, mark.getAttribute('title'), mark.getAttribute('aria-label'), mark.getAttribute('aria-haspopup')]).toEqual([
      '정본 아님',
      '정본이 아닌 데이터 — 여기 저장은 다음 배포에 사라짐 · 누르면 Alarm',
      '정본이 아닌 데이터 — 여기 저장은 다음 배포에 사라짐 · 누르면 Alarm',
      'dialog',
    ])
    fireEvent.click(mark)
    expect(pressed).toEqual(['canon'])
    view.rerender(
      <HeaderBand lines={undefined} alarm={{ label: 'Alarm', aria: 'Alarm', unread: 0 }} canon={null} theme="light" guide onGuide={() => {}} onAlarm={() => {}} onTheme={() => {}} onSidebar={() => {}} />,
    )
    expect(view.container.querySelector('.capa-canon-mark')).toBeNull()
  })
})

// ---------------------------------------------------------------- 공정 거르기(개편 views-14 · 12-04 M6 (가))

function processTable(processes: string[]): AlertTable {
  return { title: '딸린 표', columns: ['호기', '공정'], rows: processes.map((p, k) => [`DEMO-EQ-${k}`, p]), total: processes.length, file: 'demo.csv', shown: {}, help: {} }
}

const processNote = (code: string, extra: Partial<ProcessNote> = {}): ProcessNote => ({ code, kind: 'event', level: 'check', short: `${code} 글`, full: `${code} 글`, page: 'HOME', href: '', ...extra })

function processSeed(): void {
  const at = 5_000_000
  alertsStore.getState().ingest([processNote('DEMO-01', { tables: [processTable(['DEMO-공정 B', 'DEMO-공정 B', 'DEMO-공정 A'])] })], { title: '', href: '' }, at)
  alertsStore.getState().ingest([processNote('DEMO-02', { processes: [{ name: 'DEMO-공정 B', label: 'DEMO-공정 B', rows: 4 }] })], { title: '', href: '' }, at + 1)
  alertsStore.getState().ingest([processNote('DEMO-03', { tables: [processTable(['DEMO-공정 B'])] })], { title: '', href: '' }, at + 2)
  alertsStore.getState().ingest([processNote('PAGE-ERR', { level: 'error' })], { title: '', href: '' }, at + 3)
}

describe('Alarm 판 공정 거르기(개편 views-14)', () => {
  it('거르기 줄에 공정 고르기 하나 — 「모든 공정」 과 공정마다 걸린 줄 수', () => {
    processSeed()
    const view = render(panel())
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    expect(select.closest('.capa-alarm-filters')).not.toBeNull()
    expect(select.getAttribute('aria-label')).toBe('공정 거르기')
    expect([...select.options].map((option) => option.textContent)).toEqual(['모든 공정', 'DEMO-공정 B (3)', 'DEMO-공정 A (1)'])
    expect(select.value).toBe('')
    expect(codes(view.container)).toEqual(['PAGE-ERR', 'DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.queryAllByTestId('capa-alarm-proc')).toHaveLength(0)
  })

  it('공정을 고르면 그 공정 줄만 남고 줄마다 딸린 표의 그 공정 줄 수 「(n)」, 고른 조건은 거르기 줄에 보이고 「모든 공정」 으로 돌아온다', () => {
    processSeed()
    const view = render(panel())
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    fireEvent.change(select, { target: { value: 'DEMO-공정 B' } })
    expect(codes(view.container)).toEqual(['DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.getAllByTestId('capa-alarm-proc').map((node) => node.textContent)).toEqual(['(1)', '(4)', '(2)'])
    expect(select.value).toBe('DEMO-공정 B')
    expect(select.selectedOptions[0]?.textContent).toBe('DEMO-공정 B (3)')
    fireEvent.change(select, { target: { value: 'DEMO-공정 A' } })
    expect(codes(view.container)).toEqual(['DEMO-01'])
    expect(view.getAllByTestId('capa-alarm-proc').map((node) => node.textContent)).toEqual(['(1)'])
    fireEvent.change(select, { target: { value: '' } })
    expect(codes(view.container)).toEqual(['PAGE-ERR', 'DEMO-03', 'DEMO-02', 'DEMO-01'])
    expect(view.queryAllByTestId('capa-alarm-proc')).toHaveLength(0)
  })

  it('공정이 걸린 줄이 없으면 고르기는 「모든 공정」 하나로 잠긴다', () => {
    act(() => alertsStore.getState().ingest([processNote('PAGE-ERR', { level: 'error' })], { title: '', href: '' }, 1))
    const view = render(panel())
    const select = view.getByTestId('capa-alarm-process') as HTMLSelectElement
    expect([...select.options].map((option) => option.textContent)).toEqual(['모든 공정'])
    expect(select.disabled).toBe(true)
  })
})

// ---------------------------------------------------------------- 알림창 읽기 구역 aria-atomic(X6 · L17 — shell-08 남은 몫)

describe('알림창 읽기 구역 aria-atomic(X6)', () => {
  it('두 구역 모두 aria-atomic="false" — 칸이 없을 때도 · 칸이 들어 줄이 늘어도 그대로, 구역의 다른 칸도 그대로', () => {
    vi.useFakeTimers()
    try {
      const rules = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3, repeat_ms: 60000 }
      const view = render(<AlertToasts levels={LEVELS} popups={rules} />)
      const status = view.getByTestId('capa-toasts-status')
      const urgent = view.getByTestId('capa-toasts-alert')
      expect([status.getAttribute('aria-atomic'), urgent.getAttribute('aria-atomic')]).toEqual(['false', 'false'])
      act(() => alertsStore.getState().ingest([processNote('A')], { title: '', href: '' }))
      act(() => alertsStore.getState().ingest([processNote('FL-01', { level: 'info' })], { title: '', href: '' }))
      act(() => alertsStore.getState().ingest([processNote('B', { level: 'error' })], { title: '', href: '' }))
      expect(urgent.querySelectorAll('.capa-alert-said')).toHaveLength(2)
      expect(status.querySelectorAll('.capa-alert-said')).toHaveLength(1)
      expect([status.getAttribute('aria-atomic'), urgent.getAttribute('aria-atomic')]).toEqual(['false', 'false'])
      expect([status.tagName, status.getAttribute('aria-live'), urgent.getAttribute('role')]).toEqual(['OUTPUT', 'polite', 'alert'])
      expect([status.className, urgent.className]).toEqual(['capa-sr-only', 'capa-sr-only'])
    } finally {
      vi.useRealTimers()
    }
  })
})
