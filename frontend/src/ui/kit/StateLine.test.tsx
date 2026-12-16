// Purpose: 공용 상태 줄(규격 K9) 시험 — 빈 결과 한 줄이 옛 겉마다 그 자리 지금 태그 · 클래스 · 이름 그대로이고, 못 읽은 까닭은 읽기 도구가 곧바로 읽는다. 처음 받는 동안은 글 · 도는 표지 없이 뼈대 두 줄이다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { EmptyLine, LoadingLine } from './StateLine.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/kit/'))

afterEach(cleanup)

describe('빈 결과 한 줄', () => {
  it('옛 겉은 그 자리 지금 짜임 그대로, 새 자리는 규격 겉', () => {
    const view = render(
      <>
        <EmptyLine look="line">고른 조건의 표가 없습니다</EmptyLine>
        <EmptyLine look="side" title="표에서 호기를 고릅니다" testId="demo">
          고른 호기가 없습니다
        </EmptyLine>
        <EmptyLine look="board">기한 임박 호기가 없습니다</EmptyLine>
        <EmptyLine>없습니다</EmptyLine>
      </>,
    )
    expect(view.container.innerHTML).toBe(
      '<p class="capa-empty-line">고른 조건의 표가 없습니다</p>' +
        '<p class="eqm-side-empty" title="표에서 호기를 고릅니다" data-testid="demo">고른 호기가 없습니다</p>' +
        '<div class="shk-empty">기한 임박 호기가 없습니다</div>' +
        '<p class="kit-empty">없습니다</p>',
    )
  })

  it('못 읽은 까닭 한 줄은 알림 글(role=alert)', () => {
    const view = render(
      <EmptyLine look="line" alert>
        서버에 닿지 않았습니다
      </EmptyLine>,
    )
    expect(view.getByRole('alert').textContent).toBe('서버에 닿지 않았습니다')
  })
})

describe('처음 받는 중', () => {
  it('뼈대 두 줄 — 보이는 글 · 도는 표지가 없고, 무엇을 기다리는지는 읽기 도구 이름으로', () => {
    const view = render(
      <>
        <LoadingLine />
        <LoadingLine label="추가 공정을 합치는 중" />
      </>,
    )
    const lines = view.getAllByRole('status')
    expect(lines.map((line) => [line.getAttribute('aria-label'), line.getAttribute('aria-busy'), line.textContent, line.childElementCount])).toEqual([
      ['불러오는 중', 'true', '', 2],
      ['추가 공정을 합치는 중', 'true', '', 2],
    ])
    expect(view.container.querySelector('[class*=spin]')).toBeNull()
  })

  it('0.3초 뒤에 보인다(다시 받는 동안의 흐림과 같은 때) — 그 안에 온 내용 앞에서 번쩍이지 않고, 자리는 처음부터 잡는다', () => {
    const css = (file: string) => fs.readFileSync(`${src}/${file}`, 'utf8')
    const wait = /\.kit-loading \{[^}]*animation: kit-loading-wait 0s linear ([\d.]+s) backwards/.exec(css('ui/kit/stateLine.css'))?.[1]
    const dim = /\[data-stale='true'\] \{\s*animation: capa-stale-dim 0s linear ([\d.]+s)/.exec(css('styles/screens.css'))?.[1]
    expect([wait, /@keyframes kit-loading-wait \{\s*from \{\s*visibility: hidden;/.test(css('ui/kit/stateLine.css'))]).toEqual([dim, true])
    expect(dim).toBe('0.3s')
  })
})
