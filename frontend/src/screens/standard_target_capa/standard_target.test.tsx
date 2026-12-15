// Purpose: 시험 — 화면 값 → 질의.
import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { conditionParams, EMPTY_CONDITIONS, queryText, targetKey, type Texts, type WeekTable as WeekPayload } from './api.ts'
import { noteResolved, readStandardTargetPreset, useConditions } from './conditions.ts'
import { PasteDialog } from './dialogs.tsx'
import { WeekTable } from './WeekTable.tsx'
import { inlineCode } from './views.tsx'
import { Segmented, Select } from './widgets.tsx'

describe('화면 값 → 질의', () => {
  it('싣지 않은 칸(null)은 빼서 서버가 리비전 프리셋으로 채운다', () => {
    expect(conditionParams(EMPTY_CONDITIONS)).toEqual({})
  })

  it('빈 공정 목록은 「전체 공정」 으로 싣고(프리셋과 다름), 로직 칸은 하나라도 골랐을 때만 싣는다', () => {
    const params = conditionParams({
      ...EMPTY_CONDITIONS,
      processes: [],
      detail: false,
      pkg: true,
      page: 2,
      logic: [null, null],
    })
    expect(params).toEqual({ processes: '[]', detail: '0', pkg: '1', page: '2' })
    expect(conditionParams({ ...EMPTY_CONDITIONS, logic: ['26-W45', null] }).logic).toBe('["26-W45",null]')
  })

  it('질의 키에 리비전 · 조회기간 · 화면 값 · 공용 공정이 모두 든다(빠뜨리면 낡은 결과)', () => {
    const source = { revision: 'r1', period: [202601, 202612] as const }
    const key = targetKey(source, { ...EMPTY_CONDITIONS, metric: '가용대수' })
    expect(key).toEqual(['standard_target_capa', 'view', 'r1', [202601, 202612], { metric: '가용대수' }, { processes: [], origin: '' }])
    expect(queryText(source, { metric: '가용대수' })).toBe(
      '?source=revision%3Ar1&from=202601&to=202612&metric=%EA%B0%80%EC%9A%A9%EB%8C%80%EC%88%98',
    )
  })
})

describe('화면 값 칸(결정 7)', () => {
  it('리비전이 바뀌면 그 리비전 프리셋에서 다시 출발하고, 리비전 저장은 푼 여섯 칸을 읽는다', () => {
    const first = renderHook(({ revision }) => useConditions(revision), { initialProps: { revision: 'rA' } })
    act(() => first.result.current[1]({ metric: '가용대수', start: '2026-12-01' }))
    expect(first.result.current[0].metric).toBe('가용대수')
    const resolved = {
      start: '2026-12-01',
      end: '2027-03-31',
      processes: ['Mold'],
      show_detail: true,
      detail_level: 'Stack',
      output_metric: '가용대수',
    }
    noteResolved('rA', resolved)
    expect(readStandardTargetPreset('rA')).toEqual(resolved)
    first.rerender({ revision: 'rB' })
    expect(first.result.current[0]).toEqual(EMPTY_CONDITIONS)
    expect(readStandardTargetPreset('rB')).toBeNull()
  })
})

describe('부품', () => {
  it('전환 단추 줄 — 고른 항목을 다시 눌러도 바뀌지 않는다(required)', () => {
    const picked: string[] = []
    render(<Segmented label="표시 항목" options={['일 표준 가능량', '로직 분석']} value="로직 분석" onChange={(v) => picked.push(v)} />)
    fireEvent.click(screen.getByText('로직 분석'))
    fireEvent.click(screen.getByText('일 표준 가능량'))
    expect(picked).toEqual(['일 표준 가능량'])
    expect(screen.getByText('로직 분석').getAttribute('aria-pressed')).toBe('true')
  })

  it('잠긴 고르기 칸에만 까닭 풍선이 선다', () => {
    render(
      <Select
        label="공정"
        options={[]}
        value={null}
        placeholder="공정 선택"
        disabled
        help="Weeknum 칸을 먼저 고릅니다."
        onChange={() => undefined}
      />,
    )
    // 공용 풍선 부품 — 지금 help= 처럼 마크다운이라 닫힌 동안 풍선 칸이 없고, 초점 0.8초 뒤 글이 서며 표지가 그 풍선을 가리킨다.
    expect(document.querySelectorAll('[role="tooltip"]')).toHaveLength(0)
    vi.useFakeTimers()
    try {
      const mark = screen.getByRole('button', { name: '도움말' })
      fireEvent.focus(mark)
      act(() => {
        vi.advanceTimersByTime(1000)
      })
      const tooltip = screen.getByRole('tooltip')
      expect(tooltip.textContent).toBe('Weeknum 칸을 먼저 고릅니다.')
      expect(mark.getAttribute('aria-describedby')).toBe(tooltip.id)
    } finally {
      vi.useRealTimers()
    }
    expect((screen.getByLabelText('공정') as HTMLSelectElement).disabled).toBe(true)
  })

  it('서버 글의 `…` 는 글자 표지로', () => {
    const view = render(<p>{inlineCode('`●` 선택한 분류')}</p>)
    expect(view.container.querySelector('code')?.textContent).toBe('●')
  })
})

describe('주차 표', () => {
  const table: WeekPayload = {
    columns: [
      { name: '공정', label: '공정' },
      { name: '양산구분', label: '양산' },
    ],
    weeks: [
      { name: '26-W45', label: '26-W45' },
      { name: '26-W46', label: '26-W46' },
    ],
    rows: [
      { cells: ['Pre B/D', '양산'], values: ['358', ''], group: 0, boundary: null },
      { cells: ['', '시생산'], values: ['12', '13'], group: 0, boundary: 1 },
      { cells: ['Mold', '양산'], values: ['38', '42'], group: 1, boundary: 0 },
    ],
    page: null,
    widths: [126, 84],
  }

  it('분류 칸은 서버 폭으로 왼쪽에 붙고, 묶음 경계는 바뀐 분류 칸부터 굵기를 줄여 긋는다', () => {
    const view = render(<WeekTable screen="t" name="w" table={table} label="주차별 일 표준 가능량" />)
    const head = view.container.querySelectorAll('thead th')
    expect([...head].map((cell) => cell.textContent)).toEqual(['공정', '양산', '26-W45', '26-W46'])
    expect((head[1] as HTMLElement).style.left).toBe('126px')
    const rows = view.container.querySelectorAll('tbody tr')
    expect(rows[2]?.getAttribute('data-group')).toBe('odd')
    const second = rows[1]?.querySelectorAll('th, td') ?? []
    expect((second[0] as HTMLElement).style.borderTopWidth).toBe('')
    expect((second[1] as HTMLElement).style.borderTopWidth).toBe('1.64px')
    expect((second[2] as HTMLElement).style.borderTopWidth).toBe('1.64px')
    const third = rows[2]?.querySelectorAll('th, td') ?? []
    expect((third[0] as HTMLElement).style.borderTopWidth).toBe('1.8px')
    expect(view.container.querySelector('table')?.style.width).toBe(`${126 + 84 + 200}px`)
  })

  it('주차 칸 위에 손수 가로 막대(10px)가 분류 칸 폭만큼 비우고 서서 표 상자를 가리킨다(지금 horizontal_scrollbar)', () => {
    const view = render(<WeekTable screen="t" name="w" table={table} label="주차별 일 표준 가능량" />)
    const bar = view.container.querySelector('[data-testid="stc-week-scrollbar"]') as HTMLElement
    const box = view.container.querySelector('[data-testid="stc-week-table"]') as HTMLElement
    expect(bar.getAttribute('role')).toBe('scrollbar')
    expect(bar.getAttribute('aria-controls')).toBe(box.id)
    expect(bar.style.height).toBe('10px')
    expect((bar.parentElement as HTMLElement).style.paddingLeft).toBe(`${126 + 84}px`)
    // 막대가 상자보다 위다(상자 자체 막대는 CSS 로 숨김).
    expect(bar.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})

describe('붙여넣기 창', () => {
  afterEach(cleanup)
  const texts = {
    paste_title: '가용설비 붙여넣기',
    paste_text_label: '가용설비 표 붙여넣기',
    paste_apply: '붙여넣기 적용',
    paste_empty_why: '글 칸이 비었습니다.',
    template: 'CSV 양식 다운로드',
  } as unknown as Texts
  const open = (refused: boolean) =>
    render(
      <PasteDialog
        open
        refused={refused}
        texts={texts}
        templateHref="/t.csv"
        templateName="t.csv"
        busy={false}
        onApply={() => undefined}
        onClose={() => undefined}
      />,
    )

  it('창 열기가 거절되면(저장값을 못 읽음 — FL-04) 제목 줄 · 닫기만 선 빈 틀이다(지금 본문이 돌아간 st.dialog)', () => {
    const view = open(true)
    const dialog = view.getByTestId('stc-paste-dialog')
    expect(dialog.querySelector('h2')?.textContent).toBe('가용설비 붙여넣기')
    expect(dialog.querySelector('.stc-dialog-close')).not.toBeNull()
    expect(dialog.querySelector('textarea')).toBeNull()
    expect(dialog.querySelector('[data-testid="stc-template"]')).toBeNull()
    expect(dialog.querySelector('.stc-dialog-body')).toBeNull()
    expect(dialog.querySelector('[data-testid="stc-paste-apply"]')).toBeNull()
  })

  it('거절이 아니면 양식 · 글 칸 · 적용 단추가 선다', () => {
    const view = open(false)
    const dialog = view.getByTestId('stc-paste-dialog')
    expect(dialog.querySelector('textarea')).not.toBeNull()
    expect(dialog.querySelector('[data-testid="stc-template"]')).not.toBeNull()
    expect(dialog.querySelector('[data-testid="stc-paste-apply"]')).not.toBeNull()
  })
})
