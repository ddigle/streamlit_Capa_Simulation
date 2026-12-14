// Purpose: 시험 — 산출 결과 내려받기 이름(보드 MA-WORDS ④): 「내려받기 ▾」 메뉴 첫 항목은 서버 글 csv_menu, 메뉴 밖 홑 단추(확보율) · 제외 목록 단추는 서버 글 csv.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import CalculationResult from './index.tsx'

// 두 글을 일부러 다르게 — 어느 자리가 어느 글을 읽는지가 갈린다.
const TEXTS = {
  download: '내려받기',
  csv: 'CSV 내려받기',
  csv_menu: 'CSV',
  sheet: '시트 엑셀',
  page: '표시 범위',
  placeholder: '선택',
  select_all: '전체 선택',
  heatmap: '히트맵',
  picker: { title: '공정', icon: 'filter_alt', search: '찾기', search_label: '공정 찾기', all: '전체', apply: '적용', none: '없음', count: '선택 {n} / {total}' },
}

const LIST = { title: 'DEMO 제외 목록', file: 'demo_list.csv', index: 0, columns: [{ name: '공정', label: '공정' }], rows: [['DEMO-공정 A']], height: 'content' }

// 덩이 열쇠가 탭 이름으로 갈려 한 답에 세 탭 몫을 함께 싣는다. 카드 · 표 · 히트맵 상자는 싣지 않는다(그림 질의 없음).
const BLOCKS = {
  'calculation_result/title': { items: ['산출 결과'] },
  'calculation_result/tabs': {
    items: ['대당 Capa', '소요대수', '확보율'],
    icons: ['insights', 'precision_manufacturing', 'monitoring'],
    slugs: ['unit-capacity', 'required', 'securement'],
    open: '대당 Capa',
  },
  'calculation_result/texts': TEXTS,
  'calculation_result@소요대수/heading': { title: '소요대수', files: { csv: 'demo_required.csv', xlsx: 'demo_required.xlsx' } },
  'calculation_result@소요대수/lists': { items: [{ ...LIST, tab: 'required' }] },
  'calculation_result@확보율/heading': { title: '확보율', files: { csv: 'demo_securement.csv' } },
}

beforeEach(() => {
  screenValues.setState({ values: {} })
  appStore.setState({ revision: 'r1', period: [202601, 202612], resolved: true })
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () =>
        new Response(JSON.stringify({ data: { blocks: BLOCKS, view: {}, meta: {} }, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        }),
    ),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <CalculationResult />
    </QueryClientProvider>,
  )
}

/** 단추 글 — 앞 아이콘(글자 그림) 뒤 맏칸. */
function label(node: Element | null | undefined): string | null | undefined {
  return node?.lastElementChild?.textContent
}

describe('산출 결과 내려받기 이름(보드 MA-WORDS ④)', () => {
  it('소요대수 「내려받기 ▾」 메뉴 첫 항목은 csv_menu(「CSV」), 제외 목록 단추는 csv(「CSV 내려받기」)', async () => {
    writeScreenValue('calculation_result', 'tab', 'required')
    const view = mount()
    const menu = await waitFor(() => {
      const box = view.container.querySelector('[data-key="download_menu_required"]')
      expect(box).not.toBeNull()
      return box as HTMLElement
    })
    fireEvent.click(menu.querySelector('button[aria-haspopup="menu"]') as HTMLButtonElement)
    const items = [...menu.querySelectorAll('[role="menuitem"]')]
    expect(items.map(label)).toEqual(['CSV', '시트 엑셀'])
    expect(items.map((item) => item.getAttribute('download'))).toEqual(['demo_required.csv', 'demo_required.xlsx'])
    // 제외 목록 상자는 펴야 본문(원본 CSV 단추)이 선다.
    fireEvent.click(view.container.querySelector('[data-key="exclusion_list_required.0"] > button') as HTMLButtonElement)
    expect(label(view.container.querySelector('[data-key="download_exclusion_list_required.0_csv"]'))).toBe('CSV 내려받기')
  })

  it('확보율 표 제목 줄은 메뉴 없이 홑 단추 하나 — csv(「CSV 내려받기」)', async () => {
    writeScreenValue('calculation_result', 'tab', 'securement')
    const view = mount()
    const button = await waitFor(() => {
      const node = view.container.querySelector('[data-key="download_securement_csv"]')
      expect(node).not.toBeNull()
      return node
    })
    expect(label(button)).toBe('CSV 내려받기')
    expect(view.container.querySelector('[data-key^="download_menu_"]')).toBeNull()
  })
})
