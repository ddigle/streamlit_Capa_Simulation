// Purpose: 시험 — 새 화면이 짓는 CSV 칸 글의 Excel 수식 막기(text/excelCsv)가 서버 services/excel_csv.py 와 같은 사례 표(tests/fixtures/excel_csv_cases.json)의 답을 내고,
// 그 칸 글을 쓰는 내려받기(알림 표 tableCsv · 서버 칸 글 cellsCsv 의 색인 칸)가 그 꼴로 나간다.
import { describe, expect, it } from 'vitest'
import { tableCsv } from '../shell/AlertCenter.tsx'
import { cellsCsv } from '../ui/DataTable.tsx'
import { csvField, formulaLike, guardFormulaText, stripExcelTextGuard, stripPasted } from './excelCsv.ts'

type Case = { value: string; note: string; text: string; key: string }

// 사례 파일은 frontend/ 밖(tests/fixtures)이라 Vite 의 파일 문을 지나지 않게 node 의 fs 로 읽는다(시험에서만 — grid/core/cases.test.ts 와 같은 길).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/text/'))
const CASES = (JSON.parse(fs.readFileSync(`${repoRoot}/tests/fixtures/excel_csv_cases.json`, 'utf8')) as { cases: Case[] }).cases

describe('Excel 수식 막기 — 서버 excel_csv 와 같은 사례 표', () => {
  it('사례가 있다', () => {
    expect(CASES.length).toBeGreaterThan(10)
  })

  it.each(CASES.map((item) => [item.note, item] as const))('%s', (_note, item) => {
    expect(guardFormulaText(item.value)).toBe(item.text)
    expect(stripExcelTextGuard(item.text)).toBe(item.value)
    expect(stripExcelTextGuard(item.key)).toBe(item.value)
  })

  it('수식 꼴은 = · + · @ 나 수가 아닌 - — 수인 - 와 - 만으로 된 글은 뺀다', () => {
    expect(['=a', '+a', '@a', '-a', '-1+2'].every(formulaLike)).toBe(true)
    expect(['-5', '-.5', '-1e3', '-1,234', '-3.2%', '-', '--', 'a=b', ' =a', ''].some(formulaLike)).toBe(false)
  })

  it('표에 붙인 칸 판은 칸마다 한 겹만 벗긴다', () => {
    expect(stripPasted([["'-PKG", "''=x", '="007"'], ['보통', '-5', "'abc"]])).toEqual([
      ['-PKG', "'=x", '007'],
      ['보통', '-5', "'abc"],
    ])
  })

  it('CSV 칸 — 빈 값은 빈칸, 수는 그대로, 글은 막은 뒤 쉼표 · 따옴표 · 줄바꿈이면 싼다', () => {
    expect(csvField(null)).toBe('')
    expect(csvField(undefined)).toBe('')
    expect(csvField(-2)).toBe('-2')
    expect(csvField('-PKG')).toBe("'-PKG")
    expect(csvField('=HYPERLINK("u")')).toBe('"\'=HYPERLINK(""u"")"')
    expect(csvField('a,b')).toBe('"a,b"')
  })
})

describe('내려받기 자리', () => {
  it('알림 표 CSV 는 글 칸의 수식 꼴을 막는다(머리 포함)', () => {
    const table = { title: '', total: 2, file: '', shown: {}, help: {}, columns: ['=머리', '값'], rows: [['-PKG', -3], ['보통', null]] }
    expect(tableCsv(table)).toBe("'=머리,값\r\n'-PKG,-3\r\n보통,")
  })

  it('서버 칸 글 CSV 는 서버가 막은 칸 글을 그대로 잇고, 색인 칸은 여기서 막고 싼다', () => {
    const cells = { head: ['이름'], rows: [["'=x"], ['b']] }
    expect(cellsCsv(cells, [0, 1], [0], [{ value: '-r', text: '-r' }, { value: 'a,b', text: 'a,b' }])).toBe("\uFEFF,이름\n'-r,'=x\n\"a,b\",b\n")
  })
})
