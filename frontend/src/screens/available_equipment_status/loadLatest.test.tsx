// Purpose: 시험 — 「저장 전 변경」 저장 구획의 「최신 rN 불러오기(변경 버림)」(낡은 세션의 낡기 전 편집이 저장을 막을 때만).
// 지금 equipment_master_tab._render_save_section 의 render_load_latest_button — 단추 글 · 풍선은 서버 재료, 누르면 부르는 쪽이 쌍을 옮긴다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterChanges } from './MasterChanges.tsx'
import type { FlashKind, LoadLatest } from './masterTypes.ts'

afterEach(cleanup)

const LATEST: LoadLatest = {
  label: '최신 r4 불러오기(변경 버림)',
  scenario_id: 'eqs-1',
  schedule_revision_id: 'rev-4',
  help: '저장하지 않은 설비 편집(공통 칸 편집 포함)을 모두 버리고 이 설비 시나리오의 최신 r4 위에서 다시 엽니다.',
}

function view(latest: LoadLatest | null, onLoadLatest = vi.fn<() => void>(), result: { kind: FlashKind; text: string } = { kind: 'error', text: '오류 1개를 고쳐야 저장됩니다' }) {
  render(
    <MasterChanges
      changes={null}
      onOps={vi.fn<(ops: Record<string, unknown>[]) => unknown>()}
      onOpen={vi.fn<(id: string) => void>()}
      canSave
      note=""
      setNote={vi.fn<(value: string) => void>()}
      savedBy=""
      setSavedBy={vi.fn<(value: string) => void>()}
      busy={false}
      saveHelp=""
      onUndo={vi.fn<() => void>()}
      onDiscard={vi.fn<() => void>()}
      onSave={vi.fn<() => void>()}
      result={result}
      loadLatest={latest}
      onLoadLatest={onLoadLatest}
    />,
  )
  return onLoadLatest
}

describe('「최신 rN 불러오기(변경 버림)」', () => {
  it('재료가 있으면 저장 결과 줄 아래에 서고(글 · 풍선은 서버 글) 누르면 부르는 쪽에 알린다', () => {
    const onLoadLatest = view(LATEST)
    const button = screen.getByTestId('equipment_master_load_latest_v1')
    expect(button.textContent).toContain('최신 r4 불러오기(변경 버림)')
    expect(button.closest('[title]')?.getAttribute('title')).toBe(LATEST.help)
    const flash = screen.getByTestId('equipment_master_flash')
    expect(flash.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    fireEvent.click(button)
    expect(onLoadLatest).toHaveBeenCalledTimes(1)
  })

  it('재료가 없으면(낡지 않음 · 막는 칸 없음) 서지 않는다', () => {
    view(null)
    expect(screen.queryByTestId('equipment_master_load_latest_v1')).toBeNull()
  })
})

describe('리비전 저장 결과 줄 — 지금 flash.render_flash(D3)', () => {
  it('성공 · 안내는 알림창으로만(단추 아래 칸 없음), 경고 · 오류는 단추 아래 칸에도 선다', () => {
    view(null, vi.fn<() => void>(), { kind: 'success', text: '설비 데이터를 저장했습니다 — 공통 대장 r1.' })
    expect(screen.queryByTestId('equipment_master_flash')).toBeNull()
    cleanup()
    view(null, vi.fn<() => void>(), { kind: 'info', text: '편집본을 버렸습니다.' })
    expect(screen.queryByTestId('equipment_master_flash')).toBeNull()
    cleanup()
    view(null, vi.fn<() => void>(), { kind: 'warning', text: '남의 저장' })
    expect(screen.getByTestId('equipment_master_flash').textContent).toBe('남의 저장')
  })
})
