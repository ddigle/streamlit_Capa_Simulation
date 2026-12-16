// Purpose: 시험 — Admin 「DB 동기화」 몸이 지금 _render_body 차례(「복사」 → 값 줄)로 서고, 「복사」 가 서버가 지은 글을 그대로 넘기는지 본다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SYNC_COPY_NAME, SyncBody } from './SyncPanel.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const SECTION = {
  visible: true,
  title: 'DB 동기화 · 올릴 것 없음',
  lines: ['**마지막 올림** · 없음', '**세대** · 7'],
  copy: 'DB 동기화 · 올릴 것 없음 · CI/CD 눌러도 됨\n\n마지막 올림 · 없음\n세대 · 7',
  upload: false,
}

describe('DB 동기화 몸', () => {
  it('「복사」 가 값 줄 앞에 서고 서버 글을 그대로 클립보드에 넣는다', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(async () => undefined)
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    const view = render(<SyncBody section={SECTION} />)
    const copy = view.container.querySelector(`[data-key="capa_diagnostic_copy_${SYNC_COPY_NAME}"]`)
    expect(copy).not.toBeNull()
    const first = view.container.firstElementChild
    expect(first).toBe(copy)
    fireEvent.click(copy!.querySelector('button')!)
    expect(writeText).toHaveBeenCalledWith(SECTION.copy)
  })

  it('값 줄의 라벨은 굵게 — 굵은 글 표시(별표)가 글자로 남지 않는다', () => {
    const view = render(<SyncBody section={SECTION} />)
    const lines = [...view.container.querySelectorAll('.adm-caption')]
    expect(lines.map((line) => line.textContent)).toEqual(['마지막 올림 · 없음', '세대 · 7'])
    expect(lines.map((line) => line.querySelector('strong')?.textContent)).toEqual(['마지막 올림', '세대'])
  })

  it('「복사」 글이 없는 답(옛 서버)이면 단추 없이 값 줄만', () => {
    const view = render(<SyncBody section={{ ...SECTION, copy: undefined }} />)
    expect(view.container.querySelector('.adm-diag-copy')).toBeNull()
    expect(view.container.querySelectorAll('.adm-caption')).toHaveLength(2)
  })
})
