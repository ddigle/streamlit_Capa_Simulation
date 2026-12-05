// Purpose: 시험 — 가용설비가 넘길 알림 차례(screenNotes): 보는 몫의 다 받은 답에서만 — 숨겨 둔 몫의 앞 답이 다른 탭에서 해소된 알림을 되살리지 않는다.
import { beforeEach, describe, expect, it } from 'vitest'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { SCREEN, type ViewData } from './api.ts'
import { screenNotes, type Answer } from './screenNotes.ts'

const PAGE = { title: '가용설비 현황', href: SCREEN }

function state(code: string, active: boolean, fp = 'demo-fp'): AlertNote {
  return { code, kind: 'state', level: 'action', short: `${code} 상태`, full: `${code} 상태`, page: PAGE.title, href: SCREEN, scope: '', fp: active ? fp : '', active }
}

function answer(blocks: Record<string, AlertNote[]>, isFetching = false): Answer {
  const data = { blocks: Object.fromEntries(Object.entries(blocks).map(([key, items]) => [key, { items }])), meta: { today: '2026-11-02' } } as unknown as ViewData
  return { data, isFetching }
}

const NONE: Answer = { data: undefined, isFetching: false }
const MASTER = `${SCREEN}/alerts`
const SUMMARY = `${SCREEN}@Summary/alerts`

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} })
})

describe('screenNotes', () => {
  it('보는 탭 몫의 그 탭 알림 차례 — 다시 받는 중이면 아직 넘기지 않음(null)', () => {
    const master = answer({ [MASTER]: [state('EQ-12', true), state('EQ-19', false)] })
    expect(screenNotes({ tab: 'master', gap: false, mainOn: false, view: master, gapView: NONE, mainView: NONE })?.map((note) => note.code)).toEqual(['EQ-12', 'EQ-19'])
    expect(screenNotes({ tab: 'master', gap: false, mainOn: false, view: { ...master, isFetching: true }, gapView: NONE, mainView: NONE })).toBeNull()
    // 처음 여는 몫이 아직 답이 없으면 빈 차례(넘겨도 아무 일 없음 — 지금 화면도 그 회차 알림이 서기 전).
    expect(screenNotes({ tab: 'preference', gap: false, mainOn: false, view: NONE, gapView: NONE, mainView: NONE })).toEqual([])
  })

  it('「Static 대비 일정」 은 그 따로 창구, Main 의 가용대수 밖 볼 내용은 Main 따로 창구(덩이가 없으면 묶음) — 고른 답을 다시 받는 중이면 null', () => {
    const gapView = answer({ [`${SCREEN}@Summary/gap.alerts`]: [state('EQ-06', true)] })
    const bundle = answer({ [SUMMARY]: [state('EQ-20', true)] })
    expect(screenNotes({ tab: 'summary', gap: true, mainOn: false, view: bundle, gapView, mainView: NONE })?.map((note) => note.code)).toEqual(['EQ-06'])
    expect(screenNotes({ tab: 'summary', gap: true, mainOn: false, view: bundle, gapView: { ...gapView, isFetching: true }, mainView: NONE })).toBeNull()
    const mainView = answer({ [`${SCREEN}@Summary/main.alerts`]: [state('EQ-21', true)] })
    expect(screenNotes({ tab: 'summary', gap: false, mainOn: true, view: bundle, gapView: NONE, mainView })?.map((note) => note.code)).toEqual(['EQ-21'])
    expect(screenNotes({ tab: 'summary', gap: false, mainOn: true, view: bundle, gapView: NONE, mainView: { ...mainView, isFetching: true } })).toBeNull()
    expect(screenNotes({ tab: 'summary', gap: false, mainOn: true, view: bundle, gapView: NONE, mainView: answer({}) })?.map((note) => note.code)).toEqual(['EQ-20'])
  })

  it('다른 탭에서 해소된 알림을 숨겨 둔 몫의 앞 답이 되살리지 않는다 — 다시 받은 답이 오면 그때 상태로', () => {
    const ingest = (notes: AlertNote[] | null) => {
      if (notes) alertsStore.getState().ingest(notes, PAGE)
    }
    // Summary 를 보고(EQ-12 떠 있음) → 설비 마스터에서 Cut-off 저장 뒤 다시 받은 답이 EQ-12 를 해소.
    const staleSummary = answer({ [SUMMARY]: [state('EQ-12', true), state('EQ-20', true)] })
    ingest(screenNotes({ tab: 'summary', gap: false, mainOn: false, view: staleSummary, gapView: NONE, mainView: NONE }))
    ingest(screenNotes({ tab: 'master', gap: false, mainOn: false, view: answer({ [MASTER]: [state('EQ-12', false)] }), gapView: NONE, mainView: NONE }))
    const rowsAfterResolve = alertsStore.getState().rows.length
    const open = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-12' && row.resolvedAt === null).length
    expect(open()).toBe(0)
    // Summary 로 돌아옴 — 숨겨 둔 몫은 앞 답(EQ-12 떠 있음)을 든 채 다시 받는 중: 넘기지 않아 EQ-12 줄 · 칸이 되살아나지 않는다.
    ingest(screenNotes({ tab: 'summary', gap: false, mainOn: false, view: { ...staleSummary, isFetching: true }, gapView: NONE, mainView: NONE }))
    expect(open()).toBe(0)
    expect(alertsStore.getState().rows.length).toBe(rowsAfterResolve)
    // 다시 받은 답(EQ-12 해소)이 오면 그 상태로 — 새 줄 없음.
    ingest(screenNotes({ tab: 'summary', gap: false, mainOn: false, view: answer({ [SUMMARY]: [state('EQ-12', false), state('EQ-20', true)] }), gapView: NONE, mainView: NONE }))
    expect(open()).toBe(0)
    expect(alertsStore.getState().rows.length).toBe(rowsAfterResolve)
    // (앞 답을 그대로 넘기면 해소된 EQ-12 가 새 줄로 되살아난다 — 이 시험이 막는 일.)
    ingest([state('EQ-12', true)])
    expect(open()).toBe(1)
  })
})
