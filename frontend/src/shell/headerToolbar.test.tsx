// Purpose: 머리 띠 툴바 단추 — 지금 툴바 스크립트(page_guide · print_button · theme_toggle)와 같은 풍선(title) · 접근성 이름, 툴바 차례(Guide 왼쪽 「VOC」 — MB-VOC 나), 좁은 창은 Print 만 숨고 단추 크기 규칙은 넓은 창 그대로인지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HeaderBand } from './HeaderBand.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/shell/'))

afterEach(cleanup)

function band(theme: 'light' | 'dark', extra: Partial<Parameters<typeof HeaderBand>[0]> = {}) {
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
        {...extra}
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

  it('툴바 차례 — 회차 표지 · 공정 칩 · 「정본 아님」 · 변경 칩 · 공지 칩 · VOC · Guide · Alarm · Print · 테마(지금 TOOLBAR_BUTTON_ORDER 에 새 화면만 Guide 왼쪽 VOC — 보드 MB-VOC 나)', () => {
    const chip = (key: string) => <span data-key={key} />
    const view = band('light', {
      runStatus: chip('run_status'),
      processChip: chip('process_chip'),
      canon: { label: '정본 아님', title: '정본이 아닌 데이터' },
      changesChip: chip('changes_chip'),
      noticeChip: chip('notice_chip'),
      voc: true,
    })
    const toolbar = view.container.querySelector('[role=toolbar]') as HTMLElement
    expect([...toolbar.children].map((node) => node.getAttribute('data-key'))).toEqual([
      'run_status',
      'process_chip',
      'alert_center_canon',
      'changes_chip',
      'notice_chip',
      'voc_new_post_open',
      'page_guide_trigger',
      'alert_center_alarm',
      'print_button',
      'theme_toggle',
    ])
  })

  it('「VOC」 단추 — 글 「VOC」 · 풍선과 접근성 이름 「VOC 새 글 쓰기」 · 팝업을 여는 단추, 누르면 onVoc · VOC 화면이 없는 앱이면 서지 않는다', () => {
    let pressed = 0
    const view = band('light', { voc: true, onVoc: () => (pressed += 1) })
    const voc = view.container.querySelector('[data-key=voc_new_post_open]') as HTMLButtonElement
    expect([voc.textContent, voc.getAttribute('title'), voc.getAttribute('aria-label'), voc.getAttribute('aria-haspopup')]).toEqual([
      'VOC',
      'VOC 새 글 쓰기',
      'VOC 새 글 쓰기',
      'dialog',
    ])
    // Guide · Alarm · Print 와 같은 툴바 단추 꼴(투명 바탕 · 지금 .tb 크기).
    expect(voc.classList.contains('capa-button')).toBe(true)
    voc.click()
    expect(pressed).toBe(1)
    cleanup()
    expect(band('light').container.querySelector('[data-key=voc_new_post_open]')).toBeNull()
  })

  it('좁은 창(600px 이하) 규칙은 Print 를 숨길 뿐 툴바 단추 안쪽 여백 · 사이를 줄이지 않는다(지금 390 창 Guide 59×27)', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    const narrow = css.slice(css.indexOf('@media (max-width: 600px) {'))
    const body = narrow.slice(0, narrow.indexOf('\n}\n'))
    expect(body).toContain('.capa-print-button {')
    expect(body).not.toContain('.capa-toolbar')
  })

  it('툴바 단추 사이 6px · 띠 가운데보다 1.5px 위(지금 .tb 바깥 여백 6px — 두 앱 잼 tbprobe)', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    const wide = css.slice(css.indexOf('.capa-toolbar {'), css.indexOf('}', css.indexOf('.capa-toolbar {')))
    expect(wide).toContain('gap: 6px;')
    expect(wide).toContain('margin-top: -3px;')
  })
})
