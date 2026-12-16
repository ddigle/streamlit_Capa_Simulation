// Purpose: 시험 — 서버 저장 손님 규칙: 시작할 판 여섯 줄 · 새 차례표의 사본 · 판 번호 올리기(손댐 · 날 넘김 · 손댄 뒤의 날 넘김) · 차례표 목록 상한 · 사본 · 머리 판 꼴 · 보낼 때 셈.
import { describe, expect, it } from 'vitest'
import { begin, choose, copyOf, copyText, headOf, sendWait, TURNS_MAX, written, type Copy, type Head, type Save } from './storeRules.ts'

const game = (mark: unknown): Save => ({ v: 2, mark })
const head = (rev: number, made: string | null): Head => ({ rev, made, save: rev ? game(`서버${rev}`) : null })
const copy = (rev: number, turns: string[], own = 'x0'): Copy => ({ own, rev, turns, save: rev ? game(`사본${rev}`) : null })

describe('시작할 판 고르기', () => {
  it.each([
    ['서버에도 사본에도 없음 — 옮기기', head(0, null), null, 'move'],
    ['서버에 없고 사본만 있음 — 사본', head(0, null), copy(4, ['a']), 'copy'],
    ['서버에만 있음 — 서버', head(7, 'a'), null, 'server'],
    ['서버 판을 만든 차례표가 사본에 있고 번호가 큼 — 사본', head(7, 'a'), copy(9, ['a', 'b']), 'copy'],
    ['같은 판(날 넘김으로 자란 몫이 사본에 있다) — 사본', head(7, 'a'), copy(7, ['a']), 'copy'],
    ['이어 쓴 것이지만 번호가 작음(사본이 낡음) — 서버', head(7, 'a'), copy(6, ['a']), 'server'],
    ['다른 곳에서 손댄 판 — 사본의 번호가 커도 서버', head(7, 'b'), copy(99, ['a']), 'server'],
    ['번호 0 인 사본은 없는 것과 같다', head(7, 'a'), copy(0, []), 'server'],
    ['번호 0 인 사본은 없는 것과 같다(서버도 없음)', head(0, null), copy(0, []), 'move'],
  ] as const)('%s', (_why, h, c, want) => {
    expect(choose(h, c)).toBe(want)
  })

  it('새 차례표의 사본 — 주인은 새 차례표, 사본이 이기면 번호 · 손댄 차례표 그대로, 서버가 이기면 서버 것, 옮기기면 빈 사본', () => {
    expect(begin('x', head(7, 'a'), copy(9, ['a', 'b']))).toEqual({ pick: 'copy', copy: { own: 'x', rev: 9, turns: ['a', 'b'], save: game('사본9') } })
    expect(begin('x', head(7, 'b'), copy(9, ['a']))).toEqual({ pick: 'server', copy: { own: 'x', rev: 7, turns: ['b'], save: game('서버7') } })
    expect(begin('x', head(0, null), null)).toEqual({ pick: 'move', copy: { own: 'x', rev: 0, turns: [], save: null } })
  })
})

describe('판 번호 올리기', () => {
  it('손대지 않은 바뀜(날 넘김)은 번호 · 차례표 그대로 판만 갈아 쥔다', () => {
    expect(written(copy(5, ['a'], 'x'), game('자람'), false)).toEqual({ own: 'x', rev: 5, turns: ['a'], save: game('자람') })
  })

  it('처음 손대면 번호가 오르고 내 차례표가 끝에 붙으며, 그 뒤의 날 넘김도 번호를 올린다', () => {
    const first = written(copy(5, ['a'], 'x'), game(1), true)
    expect([first.rev, first.turns]).toEqual([6, ['a', 'x']])
    const grown = written(first, game(2), false)
    expect([grown.rev, grown.turns, grown.save]).toEqual([7, ['a', 'x'], game(2)])
  })

  it('번호 0(새 사람)은 손대기 전까지 아무것도 쥐지 않고, 처음 손대면 1 이 된다', () => {
    const empty = copy(0, [], 'x')
    expect(written(empty, game('자람'), false)).toBe(empty)
    expect(written(empty, game('심음'), true)).toEqual({ own: 'x', rev: 1, turns: ['x'], save: game('심음') })
  })

  it('손댄 차례표는 최근 것만 남는다 — 끝은 늘 나', () => {
    let held = copy(1, ['t0'], 't0')
    for (let i = 1; i < 50; i += 1) held = written({ ...held, own: `t${i}` }, game(i), true)
    expect(held.turns).toHaveLength(TURNS_MAX)
    expect(held.turns.at(-1)).toBe('t49')
    expect(held.turns[0]).toBe('t30')
  })
})

describe('사본 · 머리 판의 꼴', () => {
  it('적은 사본은 그대로 읽힌다', () => {
    expect(copyOf(copyText(copy(3, ['a', 'b'])))).toEqual(copy(3, ['a', 'b']))
  })

  it.each([
    null,
    '',
    '{',
    '[]',
    'null',
    JSON.stringify({ ...copy(3, ['a']), rev: 0 }),
    JSON.stringify({ ...copy(3, ['a']), rev: 1.5 }),
    JSON.stringify({ ...copy(3, ['a']), turns: [] }),
    JSON.stringify({ ...copy(3, ['a']), turns: ['a', 3] }),
    JSON.stringify({ ...copy(3, ['a']), own: null }),
    JSON.stringify({ ...copy(3, ['a']), save: { v: 1 } }),
    JSON.stringify({ ...copy(3, ['a']), save: null }),
  ])('꼴이 어긋난 사본은 없는 것이다 — %s', (text) => {
    expect(copyOf(text)).toBeNull()
  })

  it('머리 판 — 번호 0 은 판 없음, 판이 있는데 만든 이 · 꼴이 어긋나면 읽지 못한 것이다', () => {
    expect(headOf({ rev: 0, made: null, save: null })).toEqual(head(0, null))
    expect(headOf({ rev: 3, made: 'a', save: game(1) })).toEqual({ rev: 3, made: 'a', save: game(1) })
    for (const bad of [{}, { rev: -1 }, { rev: '3', made: 'a', save: game(1) }, { rev: 3, made: null, save: game(1) }, { rev: 3, made: 'a', save: { v: 3 } }, { rev: 3, made: 'a', save: null }])
      expect(headOf(bad)).toBeNull()
  })
})

describe('보낼 때', () => {
  it('조용하다 처음이면 1초 · 이어지는 동안 앞 보냄에서 5초 · 실패하면 2 · 4 · 8 · 16 · 30초', () => {
    expect(sendWait(100_000, null, 0)).toBe(1_000)
    expect(sendWait(100_000, 40_000, 0)).toBe(1_000)
    expect(sendWait(100_000, 99_000, 0)).toBe(4_000)
    expect([1, 2, 3, 4, 5, 9].map((fails) => sendWait(0, 0, fails))).toEqual([2_000, 4_000, 8_000, 16_000, 30_000, 30_000])
  })
})
