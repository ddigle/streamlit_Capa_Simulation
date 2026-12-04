// Purpose: 시험 — 기준 정보 작업 줄 단추(변경사항 적용 · 편집 취소)의 풍선은 브라우저 title 이 아닌 공용 풍선이고, 편집 취소 아이콘은 지금 edit_grid.DISCARD_ICON 이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TipButton } from './index.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/reference_data/'))
const INDEX_TSX = fs.readFileSync(`${repoRoot}/frontend/src/screens/reference_data/index.tsx`, 'utf8')
const EDIT_GRID_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid.py`, 'utf8')

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('기준 정보 작업 줄 단추', () => {
  it('풍선은 title 이 아니라 공용 풍선 — 마우스 1초 뒤 서고 단추가 그 풍선을 가리킨다', () => {
    vi.useFakeTimers()
    const view = render(<TipButton className="capa-button" dataKey="x_discard" help="이 표에서 적용하지 않은 편집을 버립니다." onClick={() => undefined} icon="delete_sweep" label="편집 취소" />)
    const button = view.getByRole('button', { name: /편집 취소/ })
    expect(button.getAttribute('title')).toBeNull()
    fireEvent.mouseEnter(button)
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    const tip = view.getByRole('tooltip', { hidden: true })
    expect(tip.textContent).toContain('적용하지 않은 편집')
    expect(button.getAttribute('aria-describedby')).toBe(tip.id)
  })

  it('편집 취소 아이콘은 지금 edit_grid.DISCARD_ICON 과 같은 글리프다', () => {
    const icon = /^DISCARD_ICON: Final = ":material\/([a-z_]+):"$/m.exec(EDIT_GRID_PY)?.[1]
    expect(icon).toBe('delete_sweep')
    const discard = INDEX_TSX.slice(INDEX_TSX.indexOf('_discard`}'), INDEX_TSX.indexOf('_discard`}') + 300)
    expect(discard).toContain(`icon="${icon}"`)
    expect(INDEX_TSX).not.toMatch(/title=\{texts\.(applyHelp|discardHelp)\}/)
  })
})
