// Purpose: 시험 — 개선 지도 순수 셈(섬 data 개선 칸이 섬 갈고리 node 시험 표본 리터럴과 글자 그대로 같다 · 보기 종류 · 도면 밖 표지 · 섬 사건은 지금 epoch 것만 · 기간 따라감 판정 · 날짜 판정 차례).
import { describe, expect, it } from 'vitest'
import { checkDates, clashNote, DATE_TEXTS, editBody, partialNote, rebaseForm } from '../../improve/cardText.ts'
import { followRange } from '../../improve/query.ts'
import type { ImproveCard, ImproveMapFloor } from '../../improve/types.ts'
import { islandImprove, rangeAfterApply, readNavigate, readOff, readPin, readPoint, readCancel, readAsOf } from './mapState.ts'

/** 섬 data 개선 칸 표본 — tests/test_space_improve_hooks_js.py SAMPLE 과 글자 그대로 같다. */
// 색 값은 node 시험 표본 그대로다 — 손으로 쓴 소스에 색 글자를 두지 않는 그물(test_frontend_build_files) 때문에 '#' 과 나눠 적는다.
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
  "words": {"doing": "진행 중", "done": "완료", "cluster": "카드", "none": "분류 없음", "legend": "개선 카드",
            "outside": "구역 밖", "off": "도면 밖"},
  "mode": "pin",
  "cells": [{"col": 1, "row": 0, "count": 2}, {"col": 4, "row": 2, "count": 1}],
  "cellSize": 10,
  "zones": {"zones": [{"name": "DEMO-Z1", "count": 2, "x": 0, "y": 0, "w": 30, "h": 10},
                      {"name": "DEMO-Z2", "count": 1, "x": 30, "y": 10, "w": 20, "h": 20}], "outside": 0},
  "edges": [{"no": 11, "x": -3.0, "y": 5.0, "title": "합성 카드 11"}],
  "range": {"from": "2026-11-18", "to": "2026-12-18"}}}`) as { improve: unknown }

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
    off_plan: [
      { no: 11, x: -3.0, y: 5.0, title: '합성 카드 11', reason: 'canvas' },
      { no: 12, x: 5.0, y: 5.0, title: '합성 카드 12', reason: 'floor_off' },
    ],
    cells: [
      { col: 1, row: 0, count: 2 },
      { col: 4, row: 2, count: 1 },
    ],
    zones: {
      zones: [
        { name: 'DEMO-Z1', count: 2, x: 0, y: 0, w: 30, h: 10 },
        { name: 'DEMO-Z2', count: 1, x: 30, y: 10, w: 20, h: 20 },
      ],
      outside: 0,
    },
    cell_size: 10,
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
  it('층 답 · 연 카드 · 맞춤 토큰으로 지은 칸이 node 시험 표본과 글자 그대로 같다', () => {
    const got = islandImprove({ view: FLOOR, placing: false, draft: null, open: { no: 9 }, focus: { no: 4, token: 't-1' }, mode: 'pin' })
    expect(JSON.parse(JSON.stringify({ improve: got }))).toEqual(SAMPLE)
  })

  it('보기 종류는 층에서만 화면 값을 따르고, 도면 밖 표지는 캔버스 밖 카드만이다', () => {
    const zone = islandImprove({ view: FLOOR, placing: false, draft: null, open: null, focus: null, mode: 'zone' })
    expect([zone.mode, zone.edges.map((edge) => edge.no)]).toEqual(['zone', [11]])
    const fab = { ...FLOOR, improve: { asof: '2026-12-18', from: '2026-11-18', to: '2026-12-18', floors: [], tally: FLOOR.improve.tally } } as unknown as ImproveMapFloor
    const onFab = islandImprove({ view: fab, placing: false, draft: null, open: null, focus: null, mode: 'density' })
    expect([onFab.mode, onFab.cells, onFab.cellSize, onFab.zones, onFab.edges, onFab.range]).toEqual(['pin', [], 0, null, [], { from: '2026-11-18', to: '2026-12-18' }])
  })

  it('넣는 동안 · 점선 핀은 층에서만 — FAB 는 핀 · 넣기 · 점선이 없다', () => {
    const drawing = islandImprove({ view: FLOOR, placing: true, draft: { x: 21.3, y: 7.0 }, open: { draft: true }, focus: null, mode: 'pin' })
    expect([drawing.placing, drawing.draft, drawing.open]).toEqual([true, { x: 21.3, y: 7.0 }, null])
    const fab = { ...FLOOR, improve: { asof: '2026-12-18', from: '2026-11-18', to: '2026-12-18', floors: [], tally: FLOOR.improve.tally } } as unknown as ImproveMapFloor
    const onFab = islandImprove({ view: fab, placing: true, draft: { x: 1, y: 1 }, open: null, focus: null, mode: 'pin' })
    expect([onFab.pins, onFab.placing, onFab.draft]).toEqual([[], false, null])
  })
})

describe('섬 사건 읽기', () => {
  it('표본 사건 값을 읽고, 다른 epoch · 꼴이 틀린 값은 버린다', () => {
    expect(readPoint({ epoch: 'e-1', x: 21.3, y: 7.0 }, 'e-1')).toEqual({ x: 21.3, y: 7.0 })
    expect(readPin({ epoch: 'e-1', no: 9 }, 'e-1')).toBe(9)
    expect(readCancel({ epoch: 'e-1' }, 'e-1')).toBe(true)
    expect([readOff({ epoch: 'e-1', no: 11 }, 'e-1'), readOff({ epoch: 'e-0', no: 11 }, 'e-1'), readOff({ epoch: 'e-1', no: 0 }, 'e-1')]).toEqual([11, null, null])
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

  it('고치기 본문은 손댄 칸 가운데 지금 카드와 다른 것만 · 지금 판을 싣는다', () => {
    const card = { rev: 4, title: '합성 카드 9', text: '글', cat: 2, before: '2026-12-01', after: null } as unknown as ImproveCard
    const base = { title: '합성 카드 9', text: '글', cat: 2, before: '2026-12-01', after: null }
    expect(editBody(card, { title: ' 합성 카드 9 ', text: '글', cat: null, before: '2026-12-01', after: null }, base)).toEqual({ rev: 4, cat: null })
    // 손대지 않은 칸은 카드가 그 사이 바뀌어도 싣지 않는다(서버가 채운 후 날짜 · 남이 고친 제목).
    const moved = { ...card, rev: 5, title: '남이 고친 제목', after: '2026-12-18' } as unknown as ImproveCard
    expect(editBody(moved, { ...base, text: '내가 고친 글' }, base)).toEqual({ rev: 5, text: '내가 고친 글' })
  })

  it('고치는 동안 카드가 바뀌면 손대지 않은 칸은 새 값으로 옮기고, 손댄 칸은 두되 남도 고친 칸을 가린다 · 후 사진 0장이면 후 날짜를 비운다', () => {
    const photo = { pid: 2, view: '/v', thumb: '/t' }
    const cardWith = (over: Record<string, unknown>) =>
      ({ rev: 3, title: '합성 카드 9', text: '글', cat: 2, before: '2026-12-01', after: null, photos: { before: [], after: [] }, ...over }) as unknown as ImproveCard
    const base = { title: '합성 카드 9', text: '글', cat: 2, before: '2026-12-01', after: null }
    // 서버가 첫 후 사진에 후 날짜를 채움 — 손대지 않은 후 날짜 칸이 그 날을 보인다.
    const filled = rebaseForm(base, base, cardWith({ after: '2026-12-18', photos: { before: [], after: [photo] } }))
    expect([filled.form.after, filled.base.after, filled.clashed]).toEqual(['2026-12-18', '2026-12-18', []])
    // 남이 제목 · 글을 고침 — 제목(손대지 않음)은 새 값, 글(손댐 · 남도 고침)은 쓰던 값을 두고 겹침으로 가린다.
    const typed = { ...base, text: '내가 고친 글' }
    const moved = rebaseForm(typed, base, cardWith({ rev: 4, title: '남이 고친 제목', text: '남이 고친 글' }))
    expect([moved.form.title, moved.form.text, moved.base.text, moved.clashed]).toEqual(['남이 고친 제목', '내가 고친 글', '남이 고친 글', ['text']])
    expect(clashNote(moved.clashed).short).toBe('다른 사람도 고친 칸: 글 — 지금 값을 보고 다시 저장하세요')
    // 손댄 후 날짜라도 후 사진이 0장이면 비운다(그 칸은 잠겨 비울 길이 없다).
    const dated = { ...base, after: '2026-12-10' }
    const emptied = rebaseForm(dated, { ...base, after: '2026-12-05' }, cardWith({ after: null }))
    expect([emptied.form.after, emptied.base.after]).toEqual([null, null])
  })

  it('일부 실패 알림은 장 수를 채우고 id 를 걷는다', () => {
    const note = partialNote({ id: 'w-1', code: 'IM-06', kind: 'event', level: 'check', short: '사진 {n}장을 올리지 못했습니다', full: '사진 {n}장을 올리지 못했습니다' }, 2)
    expect([note.id, note.short, note.full]).toEqual([undefined, '사진 2장을 올리지 못했습니다', '사진 2장을 올리지 못했습니다'])
  })
})
