// Purpose: 시험 — Admin 「Excel 붙여넣기」 창이 지금 paste_form 꼴(연 회차 PA-01 · 잠긴 「적용」 까닭 · 거절은 알림창 FL-04, 창 안 글 없음)으로 서는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { ProcessRenameTab } from './tabs.tsx'

const DUP = '표시명이 중복되었습니다: DEMO 같은 이름. 원본 공정과 표시명은 항상 1:1이어야 합니다.'
const BLOCKS: Blocks = {
  'admin_area/process_rename.heading': {
    title: '직접 편집',
    caption: '공용 버전 v1',
    version: 1,
    mark: null,
    available: null,
    csv: 'PROC_RENAME_v1.csv',
    save: '공용 공정 표시명 저장',
    placeholder: '변경 메모',
    paste: {
      title: 'Excel 붙여넣기 · 공정 표시명',
      text_label: '공정 표시명 표 붙여넣기',
      apply: '붙여넣기 표시명 적용',
      opening: '적용하면 현재 공용 표시명 전체가 교체됩니다.',
      confirm: '현재 공용 공정 표시명 전체 교체를 확인했습니다.',
      template: 'CSV 양식 다운로드',
      empty_why: '표를 붙여넣으면 누를 수 있습니다.',
      confirm_why: '확인 체크를 켜면 누를 수 있습니다.',
      opening_code: 'PA-01',
      opening_level: 'check',
    },
  },
  'admin_area/process_rename.table': { columns: [{ name: '공정', label: '공정' }, { name: '표시명', label: '표시명' }], rows: [['DEMO-A', 'DEMO 가']] },
}

function reply(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [] })
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => reply({ data: { saved: false, message: DUP, refused: { code: 'invalid', message: DUP, status: 422 } }, alerts: [], versions: {} })),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function codes(): string[] {
  return alertsStore.getState().rows.map((row) => row.code)
}

describe('Admin 「Excel 붙여넣기」 창', () => {
  it('연 회차 알림은 알림창(PA-01), 「적용」 은 글 칸이 비거나 확인이 꺼진 동안 잠기고 거절은 알림창(FL-04) — 창 안에 글이 없다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <ProcessRenameTab blocks={BLOCKS} />
      </QueryClientProvider>,
    )
    fireEvent.click(view.getByRole('button', { name: 'Excel 붙여넣기' }))
    const dialog = view.container.querySelector('dialog.adm-dialog') as HTMLDialogElement
    expect(dialog).not.toBeNull()
    expect(dialog.dataset.size).toBe('paste')
    await waitFor(() => expect(codes()).toContain('PA-01'))
    const apply = () => dialog.querySelector('[data-key="capa_paste_apply_process_rename"]') as HTMLButtonElement
    // 「적용」 은 제목 줄(작업 줄)에 선다.
    expect(apply().closest('.adm-dialog-actions')).not.toBeNull()
    expect(apply().disabled).toBe(true)
    expect(dialog.textContent).not.toContain('적용하면 현재 공용 표시명 전체가 교체됩니다.')
    fireEvent.change(dialog.querySelector('textarea') as HTMLTextAreaElement, { target: { value: '공정\t표시명\nDEMO-A\tDEMO 같은 이름\nDEMO-B\tDEMO 같은 이름' } })
    expect(apply().disabled).toBe(true)
    fireEvent.click(dialog.querySelector('input[type=checkbox]') as HTMLInputElement)
    expect(apply().disabled).toBe(false)
    fireEvent.click(apply())
    await waitFor(() => expect(codes()).toContain('FL-04'))
    expect(alertsStore.getState().rows.find((row) => row.code === 'FL-04')?.full).toBe(DUP)
    expect(dialog.querySelector('.adm-notice')).toBeNull()
    expect(dialog.textContent).not.toContain(DUP)
  })
})
