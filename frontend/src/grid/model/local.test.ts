// Purpose: 로컬 편집 꾸러미 — 칸마다 형식 · glide 꼴 거절(strict) · 줄 더하기 · 지우기(지금 값을 구워 갈아 끼움) · 옛 세대 op 버림 · CSV · 줄 잠금을 본다.
import { describe, expect, it } from 'vitest'
import { LocalTable, LocalTransport } from './local.ts'

const COLUMNS = [
  { name: '공정', fmt: { kind: 'text' } },
  { name: 'Cutoff일수', fmt: { kind: 'fixed', digits: 1, min: 0 }, help: '표준 납기 일수' },
  { name: '비고', fmt: { kind: 'text' } },
] as const

function table(rows: (string | number | null)[][] = [['DEMO-A', 20.8, 'DEMO 기준'], ['DEMO-B', 9, '']]): LocalTable {
  return new LocalTable({ table: 'DEMO_CUTOFF', title: '공정별 Cut-off', columns: COLUMNS, rows })
}

async function write(t: LocalTable, r: number, c: number, text: string): Promise<void> {
  const { store, sender } = t
  sender.queue({ op: 'write', rows: [store.rowKey(r)], cols: [store.colName(c)], values: [[text]] })
  await sender.settled()
}

describe('로컬 편집 꾸러미(st.data_editor 짝)', () => {
  it('칸마다 형식 — 글 칸은 글, 수 칸은 소수 첫째 자리', () => {
    const t = table()
    expect(t.store.displayText(0, 0)).toBe('DEMO-A')
    expect(t.store.displayText(1, 1)).toBe('9.0')
    expect(t.store.shell.valueLabels).toEqual(['공정', 'Cutoff일수', '비고'])
    expect(t.store.shell.valueHelps).toEqual([null, '표준 납기 일수', null])
  })

  it('고친 값이 지금 값으로 읽히고, 읽지 못한 글 · 범위 밖은 칸에 남기지 않는다(지금 NumberColumn 은 받지 않음)', async () => {
    const t = table()
    await write(t, 0, 1, '21.5')
    expect(t.values()[0]).toEqual(['DEMO-A', 21.5, 'DEMO 기준'])
    await write(t, 0, 1, '-3')
    await write(t, 1, 1, 'abc')
    expect(t.values().map((row) => row[1])).toEqual([21.5, 9])
    expect(t.store.badOf(0, 1)).toBeNull()
    await write(t, 1, 0, '  DEMO-C ')
    expect(t.values()[1]?.[0]).toBe('DEMO-C')
  })

  it('줄 더하기는 고친 값을 구워 끝에 빈 줄을 붙이고, 지우기는 고른 줄만 뺀다 — 같은 저장소 객체', async () => {
    const t = table()
    const store = t.store
    await write(t, 0, 2, '고친 비고')
    expect(t.addRow()).toBe(2)
    expect(t.store).toBe(store)
    expect(t.store.rows).toBe(3)
    expect(t.values()).toEqual([
      ['DEMO-A', 20.8, '고친 비고'],
      ['DEMO-B', 9, ''],
      [null, null, null],
    ])
    await write(t, 2, 0, 'DEMO-NEW')
    t.deleteRows([0])
    expect(t.values()).toEqual([
      ['DEMO-B', 9, ''],
      ['DEMO-NEW', null, null],
    ])
    // 줄 열쇠는 합성 고정 번호 — 지운 뒤에도 남은 줄의 열쇠는 그대로다.
    expect(t.store.shell.keys).toEqual(['L2', 'L3'])
  })

  it('구워 바꾸기 전 세대의 op 는 받지 않는다(줄 자리가 달라졌다)', async () => {
    const transport = new LocalTransport(
      { table: 'T', title: 'T', keyCols: [], valueCols: ['a'], fmt: { kind: 'text' }, rows: 1, keys: ['k'], keyText: [], values: [['x']] },
      { gen: 'g1', strict: true },
    )
    transport.rebase({ table: 'T', title: 'T', keyCols: [], valueCols: ['a'], fmt: { kind: 'text' }, rows: 1, keys: ['k'], keyText: [], values: [['y']] }, 'g2')
    const reply = await transport.send({ mount: 'm', known_rev: 0, ops: [{ op: 'write', seq: 1, at: 0, gen: 'g1', rows: ['k'], cols: ['a'], values: [['z']] }] })
    expect(reply.patch).toEqual([])
    expect(reply.acks).toEqual({ m: 1 })
  })

  it('CSV — 앞에 BOM, 머리 줄은 칸 이름, 쉼표 · 따옴표가 든 칸은 따옴표로 싼다, 빈칸은 빈 글', () => {
    const t = table([['DEMO, A', 20.8, 'say "hi"'], ['DEMO-B', null, '']])
    expect(t.csv()).toBe('﻿공정,Cutoff일수,비고\n"DEMO, A",20.8,"say ""hi"""\nDEMO-B,,\n')
    expect(t.csv([0, 1])).toBe('﻿공정,Cutoff일수\n"DEMO, A",20.8\nDEMO-B,\n')
  })
})

describe('로컬 편집 꾸러미 — 채우기(Ctrl+D · 손잡이)', () => {
  it('원본 덩어리를 한 방향으로 되풀이한다 — 아래는 원본 위에서부터, 위는 원본 아래에서부터', async () => {
    const t = new LocalTable({
      table: 'T',
      title: 'T',
      columns: [{ name: 'v', fmt: { kind: 'fixed', digits: 1 } }],
      rows: [[1], [2], [null], [null], [null]],
    })
    const key = (r: number) => t.store.rowKey(r)
    t.sender.queue({ op: 'fill', rows: [key(2), key(3), key(4)], cols: ['v'], src: { rows: [key(0), key(1)], cols: ['v'] }, dir: 'down' })
    await t.sender.settled()
    expect(t.values().map((row) => row[0])).toEqual([1, 2, 1, 2, 1])
    t.sender.queue({ op: 'fill', rows: [key(1), key(0)], cols: ['v'], src: { rows: [key(2), key(3)], cols: ['v'] }, dir: 'up' })
    await t.sender.settled()
    expect(t.values().map((row) => row[0])).toEqual([1, 2, 1, 2, 1])
  })
})

describe('로컬 편집 꾸러미 — 줄 잠금(지금 범용 그리드 줄 규칙)', () => {
  it('줄마다 잠긴 칸은 쓰기 · 채우기가 건너뛰고, 다른 줄 같은 칸은 고친다 — 분류 칸 글 · 잠금을 바꾸면 값은 그대로 다시 굽는다', async () => {
    const t = new LocalTable({
      table: 'DEMO_ACCESS',
      title: '접속 명단',
      columns: COLUMNS,
      rows: [
        ['DEMO-A', 1, null],
        [null, null, null],
      ],
      keyColumns: [{ name: 'No.', texts: ['1', '새 1'] }],
      rowLocks: [[true, false, false], null],
      rowWhy: ['명단 줄', null],
    })
    expect(t.store.shell.rowLocks).toEqual([[true, false, false], null])
    expect(t.store.shell.rowWhy).toEqual(['명단 줄', null])
    await write(t, 0, 0, 'DEMO-X')
    await write(t, 1, 0, 'DEMO-B')
    expect(t.values().map((row) => row[0])).toEqual(['DEMO-A', 'DEMO-B'])
    const key = (r: number) => t.store.rowKey(r)
    t.sender.queue({ op: 'fill', rows: [key(0)], cols: ['공정'], src: { rows: [key(1)], cols: ['공정'] }, dir: 'up' })
    await t.sender.settled()
    expect(t.values()[0]?.[0]).toBe('DEMO-A')
    // 같은 꾸밈은 바뀜 없음 · 바꾸면 껍데기만 다시(같은 줄 열쇠 · 값 그대로).
    expect(t.decorate({ keyColumns: [{ name: 'No.', texts: ['1', '새 1'] }], rowLocks: [[true, false, false], null], rowWhy: ['명단 줄', null] })).toBe(false)
    const keys = [...t.store.shell.keys]
    expect(t.decorate({ keyColumns: [{ name: 'No.', texts: ['1', '2'] }], rowLocks: [[true, false, false], [true, false, false]], rowWhy: ['명단 줄', '명단 줄'] })).toBe(true)
    t.refresh()
    expect(t.store.shell.keys).toEqual(keys)
    expect(t.store.keyText(1, 0)).toBe('2')
    expect(t.values().map((row) => row[0])).toEqual(['DEMO-A', 'DEMO-B'])
    await write(t, 1, 0, 'DEMO-C')
    expect(t.values()[1]?.[0]).toBe('DEMO-B')
  })
})
