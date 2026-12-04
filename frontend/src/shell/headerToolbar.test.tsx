// Purpose: 머리 띠 툴바 단추 — 지금 툴바 스크립트(page_guide · print_button · theme_toggle)와 같은 풍선(title) · 접근성 이름, 좁은 창은 Print 만 숨고 단추 크기 규칙은 넓은 창 그대로인지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HeaderBand } from './HeaderBand.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/shell/'))

afterEach(cleanup)

function band(theme: 'light' | 'dark') {
  const noop = () => undefined
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <HeaderBand
        lines={undefined}
        alarm={{ label: 'Alarm', aria: 'Alarm', unread: 0 }}
        theme={theme}
        guide
        onGuide={noop}
        onAlarm={noop}
        onTheme={noop}
        onSidebar={noop}
      />
    </QueryClientProvider>,
  )
}

describe('머리 띠 툴바 단추', () => {
  it('Guide · Print · 테마 단추의 풍선 · 접근성 이름은 지금 툴바 스크립트 글 그대로다', () => {
    const view = band('light')
    const guide = view.container.querySelector('[data-key=page_guide_trigger]') as HTMLElement
    expect(guide.textContent).toBe('Guide')
    expect(guide.getAttribute('title')).toBe('이 화면의 설정과 쓰는 법')
    expect(guide.getAttribute('aria-label')).toBe('이 화면의 설정과 쓰는 법')
    const print = view.container.querySelector('[data-key=print_button]') as HTMLElement
    expect([print.getAttribute('title'), print.getAttribute('aria-label')]).toEqual(['이 화면을 인쇄합니다', '인쇄'])
    const theme = view.container.querySelector('[data-key=theme_toggle]') as HTMLElement
    expect([theme.textContent, theme.getAttribute('title'), theme.getAttribute('aria-label')]).toEqual([
      'Dark',
      '어두운 테마로 바꿉니다',
      '어두운 테마로 바꿉니다',
    ])
    cleanup()
    const dark = band('dark').container.querySelector('[data-key=theme_toggle]') as HTMLElement
    expect([dark.textContent, dark.getAttribute('title'), dark.getAttribute('aria-label')]).toEqual([
      'Light',
      '밝은 테마로 바꿉니다',
      '밝은 테마로 바꿉니다',
    ])
  })

  it('좁은 창(600px 이하) 규칙은 Print 를 숨길 뿐 툴바 단추 안쪽 여백 · 사이를 줄이지 않는다(지금 390 창 Guide 59×27)', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    const narrow = css.slice(css.indexOf('@media (max-width: 600px) {'))
    const body = narrow.slice(0, narrow.indexOf('\n}\n'))
    expect(body).toContain('.capa-print-button {')
    expect(body).not.toContain('.capa-toolbar')
  })

  it('툴바 단추 사이 6px · 띠 가운데보다 1.5px 위 · 좁은 창도 끝 단추가 창 오른쪽 20px(지금 .tb 바깥 여백 6px — 두 앱 잼 tbprobe)', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    const block = (from: number) => css.slice(css.indexOf('.capa-toolbar {', from), css.indexOf('}', css.indexOf('.capa-toolbar {', from)))
    const wide = block(0)
    expect(wide).toContain('gap: 6px;')
    expect(wide).toContain('margin-top: -3px;')
    const narrowAt = css.indexOf('@media (max-width: 767.98px) {')
    const narrow = block(narrowAt)
    expect(css.indexOf('.capa-toolbar {', narrowAt)).toBeLessThan(css.indexOf('\n}\n', narrowAt))
    expect(narrow).toContain('margin-right: 10px;')
  })
})
