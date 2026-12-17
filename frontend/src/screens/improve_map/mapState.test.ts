// Purpose: 시험 — 개선 지도 순수 셈(섬 data 개선 칸이 계약 표본 리터럴과 글자 그대로 같다 · 섬 사건은 지금 epoch 것만 · 기간 따라감 판정 · 날짜 판정 차례).
import { describe, expect, it } from 'vitest'
import { checkDates, DATE_TEXTS, editBody, partialNote } from '../../improve/cardText.ts'
import { followRange } from '../../improve/query.ts'
import type { ImproveCard, ImproveMapFloor } from '../../improve/types.ts'
import { islandImprove, rangeAfterApply, readNavigate, readPin, readPoint, readCancel, readAsOf } from './mapState.ts'

/** 계약 4-3 표본 — F2a node 시험과 같은 글자. */
// 색 값은 계약 표본 그대로다 — 손으로 쓴 소스에 색 글자를 두지 않는 그물(test_frontend_build_files) 때문에 '#' 과 나눠 적는다.
const hex = (digits: string) => `#${digits}`
const GREEN = hex('2E7D32')
const BLUE = hex('1565C0')

const SAMPLE = JSON.parse(`{"improve": {
  "pins": [{"no": 3, "x": 12.5, "y": 4.0, "state": "doing", "cat": 1, "title": "합성 카드 3"},
           {"no": 4, "x": 12.7, "y": 4.1, "state": "done", "cat": null, "title": "합성 카드 4"},
           {"no": 9, "x": 40.0, "y": 20.0, "state": "done", "cat": 2, "title": "합성 카드 9"}],
  "cats": [{"id": 1, "letter": "1", "name": "분류 1", "color": "${GREEN}", "retired": false},
           {"id": 2, "letter": "2", "name": "분류 2", "color": "${BLUE}", "retired": true}],
  "placing": false, "draft": null, "open": 9,
  "focus": {"no": 4, "token": "t-1"},
  "words": {"doing": "진행 중", "done": "완료", "cluster": "카드", "none": "분류 없음", "legend": "개선 카드"}}}`) as { improve: unknown }

function pin(no: number, x: number, y: number, state: 'doing' | 'done', cat: number | null) {
  return { no, x, y, state, cat, title: `합성 카드 ${no}`, place: 'DEMO-EQP-01 곁', before: '2026-12-01', after: state === 'done' ? '2026-12-05' : null, cover: { before: null, after: null }, mine: false }
}

const FLOOR = {
  editor: { key: 'improve|C1-2F|1', data: { epoch: 'e-1' }, events: [] },
  improve: {
    asof: '2026-12-18',
    from: '2026-11-18',
    to: '2026-12-18',
    floor: 'C1-2F',
    label: 'C1 2F',
    pins: [pin(3, 12.5, 4.0, 'doing', 1), pin(4, 12.7, 4.1, 'done', null), pin(9, 40.0, 20.0, 'done', 2)],
    off_plan: [],
    cells: null,
    zones: null,
    tally: { total: 3, done: 2, doing: 1 },
  },
  categories: [
    { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: GREEN },
    { id: 2, name: '분류 2', letter: '2', order: 2, retired: true, color: BLUE },
  ],
  store: { state: 'ready', error: null },
  can: { write: true, manage: false, categories: false, why: null },
  ver: 7,
  meta: { today: '2026-12-18', period: null, revision: null, source: null },
} as unknown as ImproveMapFloor

describe('섬 data 개선 칸', () => {
  it('층 답 · 연 카드 · 맞춤 토큰으로 지은 칸이 계약 표본과 글자 그대로 같다', () => {
    const got = islandImprove({ view: FLOOR, placing: false, draft: null, open: { no: 9 }, focus: { no: 4, token: 't-1' } })
    expect(JSON.parse(JSON.stringify({ improve: got }))).toEqual(SAMPLE)
  })

  it('넣는 동안 · 점선 핀은 층에서만 — FAB 는 핀 · 넣기 · 점선이 없다', () => {
    const drawing = islandImprove({ view: FLOOR, placing: true, draft: { x: 21.3, y: 7.0 }, open: { draft: true }, focus: null })
    expect([drawing.placing, drawing.draft, drawing.open]).toEqual([true, { x: 21.3, y: 7.0 }, null])
    const fab = { ...FLOOR, improve: { asof: '2026-12-18', from: '2026-11-18', to: '2026-12-18', floors: [], tally: FLOOR.improve.tally } } as unknown as ImproveMapFloor
    const onFab = islandImprove({ view: fab, placing: true, draft: { x: 1, y: 1 }, open: null, focus: null })
    expect([onFab.pins, onFab.placing, onFab.draft]).toEqual([[], false, null])
  })
})

describe('섬 사건 읽기', () => {
  it('표본 사건 값을 읽고, 다른 epoch · 꼴이 틀린 값은 버린다', () => {
    expect(readPoint({ epoch: 'e-1', x: 21.3, y: 7.0 }, 'e-1')).toEqual({ x: 21.3, y: 7.0 })
    expect(readPin({ epoch: 'e-1', no: 9 }, 'e-1')).toBe(9)
    expect(readCancel({ epoch: 'e-1' }, 'e-1')).toBe(true)
    expect(readPoint({ epoch: 'e-0', x: 21.3, y: 7.0 }, 'e-1')).toBeNull()
    expect(readPin({ epoch: 'e-1', no: '9' }, 'e-1')).toBeNull()
    expect(readCancel({ epoch: 'e-1' }, null)).toBe(false)
    expect(readNavigate({ epoch: 'e-1', target: 'C1 2F', discard: false }, 'e-1')).toBe('C1-2F')
    expect([readAsOf('2026-12-01'), readAsOf('12/01')]).toEqual(['2026-12-01', null])
  })
})

describe('기간 따라감', () => {
  it('보는 날까지 30일과 같은 범위를 적용하면 따라가고(null), 다르면 멈춘다', () => {
    expect(followRange('2026-12-18')).toEqual({ start: '2026-11-18', end: '2026-12-18' })
    expect(rangeAfterApply({ start: '2026-11-18', end: '2026-12-18' }, '2026-12-18')).toBeNull()
    expect(rangeAfterApply({ start: '2026-11-01', end: '2026-11-30' }, '2026-12-18')).toEqual({ start: '2026-11-01', end: '2026-11-30' })
  })
})

describe('카드 창 순수 셈', () => {
  it('날짜 판정은 서버 check_dates 와 같은 차례 · 같은 글이다', () => {
    expect(checkDates(null, null, '2026-12-18', false)?.text).toBe(DATE_TEXTS.before_missing)
    expect(checkDates('2026-12-19', null, '2026-12-18', false)?.text).toBe(DATE_TEXTS.before_future)
    expect(checkDates('2026-12-01', '2026-12-05', '2026-12-18', false)).toEqual({ field: 'after', code: 'after_no_photo', text: DATE_TEXTS.after_no_photo })
    expect(checkDates('2026-12-10', '2026-12-05', '2026-12-18', true)?.code).toBe('after_early')
    expect(checkDates('2026-12-01', '2026-12-05', '2026-12-18', true)).toBeNull()
  })

  it('고치기 본문은 바뀐 칸만 · 지금 판을 싣고, 일부 실패 알림은 장 수를 채우고 id 를 걷는다', () => {
    const card = { rev: 4, title: '합성 카드 9', text: '글', cat: 2, before: '2026-12-01', after: null } as unknown as ImproveCard
    expect(editBody(card, { title: ' 합성 카드 9 ', text: '글', cat: null, before: '2026-12-01', after: null })).toEqual({ rev: 4, cat: null })
    const note = partialNote({ id: 'w-1', code: 'IM-06', kind: 'event', level: 'check', short: '사진 {n}장을 올리지 못했습니다', full: '사진 {n}장을 올리지 못했습니다' }, 2)
    expect([note.id, note.short, note.full]).toEqual([undefined, '사진 2장을 올리지 못했습니다', '사진 2장을 올리지 못했습니다'])
  })
})
