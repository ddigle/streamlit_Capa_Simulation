// Purpose: 공용 작은 표(규격 K3 small) 시험 — 손 표 여섯을 옮기기 전 짜임으로 떠 둔 그려 낸 글과 같은지 옛 겉마다 견주고(머리 칸 scope 만 모든 겉에 더함), 규격 겉의 줄 높이 단계 · 수 칸 오른쪽 맞춤 · 키보드로 굴리는 상자를 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SMALL_TABLE_LOOKS, SmallTable, type LegacySmallTableLook } from './SmallTable.tsx'

afterEach(cleanup)

// 옮기기 전 코드(엑셀·CSV 미리보기 · 호기 상세 비가동 · 가상 제품 목록 · Past 미리보기 · 누적 진척 주차 기록 · Alarm 딸린 표)의 짜임으로 뜬 글.
const TABLE: Record<LegacySmallTableLook, string> = {
  import:
    '<div class="eq-import-scroll"><table class="eq-import-table"><thead><tr><th scope="col">공정</th><th scope="col">월</th><th scope="col">대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td>3</td></tr><tr><td>DEMO-P02</td><td></td><td>1.5</td></tr></tbody></table></div>',
  mini:
    '<table class="eqm-mini"><thead><tr><th>공정</th><th>월</th><th>대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td>3</td></tr><tr><td>DEMO-P02</td><td></td><td>1.5</td></tr></tbody></table>',
  st:
    '<div class="capa-st-mini-table"><table><thead><tr><th>공정</th><th>월</th><th>대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td>3</td></tr><tr><td>DEMO-P02</td><td></td><td>1.5</td></tr></tbody></table></div>',
  hs:
    '<div class="hs-table-scroll hs-table-tall"><table class="hs-table" aria-label="DEMO 미리보기"><thead><tr><th>공정</th><th>월</th><th>대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td data-align="right">3</td></tr><tr><td>DEMO-P02</td><td></td><td data-align="right">1.5</td></tr></tbody></table></div>',
  shk:
    '<div class="shk-records-wrap"><table class="shk-records" data-key="demo"><thead><tr><th>공정</th><th>월</th><th>대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td>3</td></tr><tr><td>DEMO-P02</td><td></td><td>1.5</td></tr></tbody></table></div>',
  alarm:
    '<div class="capa-alarm-tscroll" tabindex="0"><table><thead><tr><th>공정</th><th class="is-hint" title="DEMO 풀이">월</th><th>대수</th></tr></thead><tbody><tr><td>DEMO-P01</td><td>26.11</td><td class="is-num">3</td></tr><tr><td>DEMO-P02</td><td></td><td class="is-num">1.5</td></tr></tbody></table></div>',
}
const NAMED: Partial<Record<LegacySmallTableLook, { label?: string; name?: string }>> = { hs: { label: 'DEMO 미리보기' }, shk: { name: 'demo' } }
const ROWS = [
  ['DEMO-P01', '26.11', 3],
  ['DEMO-P02', null, 1.5],
]

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/kit/'))
/** 고른 이름의 선언(주석을 걷은 CSS). */
function rule(path: string, selector: string): string {
  const css = fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  return [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter((match) => (match[1] ?? '').split(',').some((part) => part.trim() === selector))
    .map((match) => match[2] ?? '')
    .join(';')
}

describe('공용 작은 표', () => {
  // 세로로 굴리는 상자에 든 겉 — 가상 제품 목록(st)은 가로로만 밀고, 호기 상세(mini)는 굴림 상자가 없다.
  it.each([
    ['kit', 'ui/kit/smallTable.css', '.kit-table th'],
    ['import', 'screens/available_equipment_status/tables.css', '.eq-import-table th'],
    ['hs', 'screens/home_settings/settings.css', '.hs-table th'],
    ['shk', 'screens/required_shortening/shortening.css', '.shk-records th'],
    ['alarm', 'styles/shell.css', '.capa-alarm-tscroll th'],
  ])('%s 겉 — 머리 줄은 굴려도 남는다', (_look, path, selector) => {
    expect(rule(path, selector).replace(/\s+/g, ' ')).toContain('position: sticky; top: 0')
  })

  it.each(SMALL_TABLE_LOOKS.filter((look) => look !== 'kit'))('%s 겉 — 옮기기 전과 같은 짜임 · 클래스', (look) => {
    const columns = look === 'alarm' ? ['공정', { name: '월', help: 'DEMO 풀이' }, '대수'] : ['공정', '월', '대수']
    const view = render(<SmallTable look={look} columns={columns} rows={ROWS} {...NAMED[look]} />)
    const bare = (html: string) => html.replace(/ scope="col"/g, '').replace(/<th[^>]*>/g, (tag) => (tag.match(/[\w-]+(?:="[^"]*")?/g) ?? []).sort().join(' '))
    expect(bare(view.container.innerHTML)).toBe(bare(TABLE[look]))
    expect(view.getAllByRole('columnheader').every((cell) => cell.getAttribute('scope') === 'col')).toBe(true)
  })

  it('규격 겉 — 줄 높이는 단계 이름, 수 칸만 오른쪽, 굴림 상자는 Tab 이 닿는다', () => {
    const view = render(<SmallTable label="DEMO 표" row="compact" columns={['공정', '월', '대수']} rows={[...ROWS, ['DEMO-P03', { text: '1.2', num: true }, undefined]]} />)
    const box = view.getByRole('table', { name: 'DEMO 표' }).parentElement as HTMLElement
    expect([box.className, box.dataset.row, box.tabIndex]).toEqual(['kit-table', 'compact', 0])
    const cells = view.getAllByRole('cell').map((cell) => [cell.textContent, cell.dataset.align])
    expect(cells).toEqual([
      ['DEMO-P01', undefined],
      ['26.11', undefined],
      ['3', 'right'],
      ['DEMO-P02', undefined],
      ['', undefined],
      ['1.5', 'right'],
      ['DEMO-P03', undefined],
      ['1.2', 'right'],
      ['', undefined],
    ])
    // 수만 든 칸은 머리도 값과 같은 쪽 — 글이 섞인 칸은 왼쪽 그대로.
    expect(view.getAllByRole('columnheader').map((cell) => cell.dataset.align)).toEqual([undefined, undefined, 'right'])
  })
})
