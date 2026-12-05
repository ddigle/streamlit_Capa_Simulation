// Purpose: 시험 — Admin 「Excel 붙여넣기」 창 크기 조절 · 기억이 지금 paste_window 셈 그대로다(최소 폭 360 · 글 칸 100 · 창 안 32px, 폭은 손 이동의 두 배, 기억 키 capa-paste-size:paste, 두 번 누르면 기본, 모서리 방향키 40 — 12차 b93).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { clampPasteSize, dragPasteSize, parsePasteSize, PASTE_HANDLE_LABEL, PASTE_SIZE_STORAGE_KEY } from './pasteSize.ts'
import { ProcessRenameTab } from './tabs.tsx'

const PASTE = { title: 'Excel 붙여넣기 · 공정 표시명', text_label: '붙여넣기', apply: '적용', opening: '열림', confirm: '확인' }
const BLOCKS: Blocks = {
  'admin_area/process_rename.heading': { title: '직접 편집', caption: 'v1', version: 1, mark: null, available: null, csv: 'P.csv', save: '저장', placeholder: '메모', paste: PASTE },
  'admin_area/process_rename.table': { columns: [{ name: '공정', label: '공정' }, { name: '표시명', label: '표시명' }], rows: [['DEMO-A', 'DEMO 가']] },
}

function openPaste() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <ProcessRenameTab blocks={BLOCKS} />
    </QueryClientProvider>,
  )
  fireEvent.click(view.getByRole('button', { name: 'Excel 붙여넣기' }))
  return { view, dialog: view.container.querySelector('dialog.adm-dialog') as HTMLDialogElement }
}

beforeEach(() => {
  window.localStorage.clear()
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})
afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('붙여넣기 창 크기 셈(지금 paste-window-core)', () => {
  it('끝은 창 안 32px · 최소 폭 360 · 글 칸 100 ~ 창 높이 − 글 칸 밖 높이, 끌면 폭은 손 이동의 두 배', () => {
    expect(clampPasteSize({ width: 2000, text: 2000 }, { width: 1440, height: 900 }, 300)).toEqual({ width: 1408, text: 600 })
    expect(clampPasteSize({ width: 10, text: 10 }, { width: 1440, height: 900 })).toEqual({ width: 360, text: 100 })
    expect(clampPasteSize({ width: 500, text: 300 }, { width: 300, height: 900 })).toEqual({ width: 360, text: 300 })
    expect(dragPasteSize({ width: 800, text: 220 }, { x: 30, y: 40 }, { x: true, y: false })).toEqual({ width: 860, text: 220 })
    expect(dragPasteSize({ width: 800, text: 220 }, { x: 30, y: 40 }, { x: false, y: true })).toEqual({ width: 800, text: 260 })
    expect(parsePasteSize('{"width":900,"text":300}')).toEqual({ width: 900, text: 300 })
    expect(parsePasteSize('깨진 값')).toBeNull()
  })

  it('창에 손잡이 셋(모서리는 단추 · 이름 · Tab), 방향키로 기억하고 두 번 누르면 기본 크기 · 기억 지움, 다시 열면 기억한 크기', async () => {
    const first = openPaste()
    const handles = [...first.dialog.querySelectorAll('[data-paste-handle]')].map((node) => node.getAttribute('data-paste-handle'))
    expect(handles).toEqual(['right', 'bottom', 'corner'])
    const corner = first.dialog.querySelector('[data-paste-handle="corner"]') as HTMLElement
    expect(corner.getAttribute('role')).toBe('button')
    expect(corner.tabIndex).toBe(0)
    expect(corner.getAttribute('aria-label')).toBe(PASTE_HANDLE_LABEL)
    expect(first.dialog.hasAttribute('data-sized')).toBe(false)
    fireEvent.keyDown(corner, { key: 'ArrowRight' })
    expect(first.dialog.hasAttribute('data-sized')).toBe(true)
    const saved = parsePasteSize(window.localStorage.getItem(PASTE_SIZE_STORAGE_KEY))
    expect(saved?.width).toBe(360)
    expect(first.dialog.style.getPropertyValue('--adm-paste-w')).toBe('360px')
    cleanup()
    const again = openPaste()
    // 기억한 크기는 창이 열린 뒤 다음 그림에 입힌다.
    await waitFor(() => expect(again.dialog.hasAttribute('data-sized')).toBe(true))
    fireEvent.doubleClick(again.dialog.querySelector('[data-paste-handle="corner"]') as HTMLElement)
    expect(again.dialog.hasAttribute('data-sized')).toBe(false)
    expect(window.localStorage.getItem(PASTE_SIZE_STORAGE_KEY)).toBeNull()
  })
})
