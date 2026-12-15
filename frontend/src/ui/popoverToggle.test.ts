// Purpose: 팝오버 여는 단추 자리(지금 st.popover — 앞 아이콘 ↔ 글 7px · 글 ↔ 펼침 아이콘 1.75px · 펼침 아이콘 오른쪽 -4.375px · 오른쪽 안 여백 0.75rem)가 공용 꼴 하나로 있고 손으로 지은 팝오버 단추 셋이 그 꼴을 쓰는지 본다.
import { render } from '@testing-library/react'
import { createElement, type FC } from 'react'
import { describe, expect, it } from 'vitest'
import { Popover as AdminPopover } from '../screens/admin_area/parts.tsx'
import { DownloadMenu as CalcDownloads } from '../screens/calculation_result/controls.tsx'
import { DownloadMenu as DetailDownloads } from '../screens/process_capa_detail/Controls.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

function rule(selector: string): string {
  const text = fs.readFileSync(`${src}/styles/screens.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if ((match[1] ?? '').trim() === selector) return (match[2] ?? '').replace(/\s+/g, ' ').trim()
  }
  return ''
}

describe('팝오버 여는 단추 자리(지금 st.popover 잰 값)', () => {
  it('앞 아이콘 ↔ 글 7px, 끝 펼침 아이콘은 1.75px 떨어져 오른쪽으로 -4.375px', () => {
    expect(rule('button.capa-popover-toggle[aria-expanded]')).toBe('gap: 7px; padding-right: 0.75rem;')
    expect(rule('button.capa-popover-toggle[aria-expanded] > .capa-icon:last-child:not(:first-child)')).toBe('margin: 1.75px -4.375px 0 -5.25px;')
    // 자리는 이 규칙 하나 — 앞 아이콘 바깥 여백은 0(화면 규칙의 margin-right 7px 를 덮음, 사이는 gap 7px 하나).
    expect(rule('button.capa-popover-toggle[aria-expanded] > .capa-icon:first-child:not(:last-child)')).toBe('margin-right: 0;')
  })

  it('산출 결과 · 공정 Capa 상세 「내려받기 ▾」 · Admin 팝오버 단추가 그 꼴을 쓴다', () => {
    const drawn = [
      createElement(CalcDownloads, { label: '내려받기', name: 'demo', items: [] }),
      createElement(DetailDownloads, { label: '내려받기', dataKey: 'demo', items: [] }),
      createElement(AdminPopover as FC<{ label: string; name: string }>, { label: 'DEMO 판', name: 'demo' }),
    ]
    for (const item of drawn) {
      const view = render(item)
      expect(view.getByRole('button').classList.contains('capa-popover-toggle')).toBe(true)
      view.unmount()
    }
  })
})
