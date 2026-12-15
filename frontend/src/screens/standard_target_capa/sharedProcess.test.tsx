// Purpose: 시험 — 표준 목표가 공용 공정을 주차 표 · CSV 질의에만 싣고 카드 「공정 필터」 · 리비전 저장 · 양식 · 붙여넣기에는 넣지 않는 것, 사이드바 「공정」 줄(주차 표가 선 회차에만) · 표지 · 판의 보냄.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { appStore } from '../../state/app.ts'
import { screenValueKey, screenValues } from '../../state/screenValues.ts'
import { markOf, sharedProcessStore } from '../../state/sharedProcess.ts'
import { EMPTY_CONDITIONS, targetKey, templateCsvHref, weeklyCsvHref } from './api.ts'
import { readStandardTargetPreset } from './conditions.ts'
import StandardTarget from './index.tsx'

const SCREEN = 'standard_target_capa'
const OPTIONS = ['Saw', 'DA', 'Mold']
const PICKER = { title: '공정', icon: 'filter_alt', search: '찾기', search_label: '공정 찾기', all: '전체', apply: '적용', none: '없음', count: '선택 {n} / {total}' }
const SOURCE = { revision: 'r1', period: [202611, 202712] as const }

const TABLE = {
  columns: [{ name: '공정', label: '공정' }],
  widths: [120],
  weeks: [{ name: '2026-W45', label: '26-W45' }],
  rows: [{ cells: ['Saw'], values: ['360'], group: 0, boundary: null }],
  page: null,
}
const BODIES: Record<string, Record<string, unknown>> = {
  '대당 일 Capa': { kind: 'weekly', heading: '주차별 대당 일 Capa', csv: { name: 'x.csv' }, missing: null, table: TABLE },
  가용대수: { kind: 'empty', heading: '주차별 가용대수', line: '저장된 주차별 가용대수가 없습니다.' },
  '로직 분석': { kind: 'logic', heading: '로직 분석' },
}

function viewOf(url: string): Record<string, unknown> {
  const query = new URL(url, 'http://x').searchParams
  const picked = JSON.parse(query.get('processes') ?? '[]') as string[]
  const metric = query.get('metric') ?? '대당 일 Capa'
  // 공용 공정 줄의 선택지는 카드가 고른 공정(비면 전체)이고, 줄은 주차 표가 선 회차에만 선다(서버 shared_process_view).
  const card = picked.length ? OPTIONS.filter((value) => picked.includes(value)) : OPTIONS
  const held = card.filter((value) => query.getAll('process').includes(value))
  return {
    body: BODIES[metric],
    texts: { csv: 'CSV 내려받기' },
    card: { label: '표준 목표 조건', icon: 'tune' },
    dates: { label: '조회일', start: '2026-11-01', end: '2027-12-31', min: '2026-11-01', max: '2027-12-31' },
    filter: {
      label: '공정 필터',
      help: '풍선',
      placeholder: '전체 공정',
      options: OPTIONS.map((value) => ({ value, label: value })),
      selected: picked,
      public_default: [],
      override: picked.length > 0,
      badge: { text: '공용 기본값 적용', color: 'green' },
      caption: '리비전 공용 기본값 · 전체 공정',
      restore: '복원',
      clear: '선택 해제',
    },
    output: { label: '표시 항목', options: Object.keys(BODIES), value: metric, help: '' },
    detail: { label: '상세', value: false, shown: true },
    level: { label: '수준', options: [], value: '제품정보', shown: false },
    process: {
      row:
        metric === '대당 일 Capa'
          ? {
              slug: 'process',
              name: '공정',
              screen: '표준 목표',
              status: null,
              value: held.length ? held.join(' · ') : `전체 ${card.length}공정`,
              pending: false,
              disabled: false,
              options: card,
              texts: card,
              selected: held,
            }
          : null,
      options: card,
      picker: PICKER,
    },
  }
}

const asked: string[] = []

beforeEach(() => {
  asked.length = 0
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
  screenValues.setState({ values: { [screenValueKey(SCREEN, 'card.standard_target')]: true } })
  appStore.setState({ revision: 'r1', period: [202611, 202712], resolved: true, screenConditions: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      asked.push(url)
      const blocks = {
        [`${SCREEN}/conditions`]: { items: ['조회기간'], rows: [{ slug: 'period', name: '조회기간', status: null, value: '선택', pending: false }], selected: [202611, 202712] },
        [`${SCREEN}/alerts`]: { items: [] },
      }
      return new Response(JSON.stringify({ data: { blocks, view: viewOf(url), meta: { today: '2026-12-15' } }, alerts: [], versions: {} }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      })
    }),
  )
})

afterEach(() => {
  cleanup()
  document.body.replaceChildren()
  vi.unstubAllGlobals()
})

async function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const slot = document.createElement('div')
  document.body.append(slot)
  const shown = render(
    <QueryClientProvider client={client}>
      <CardSlotContext.Provider value={slot}>
        <StandardTarget />
      </CardSlotContext.Provider>
    </QueryClientProvider>,
  )
  await waitFor(() => expect(appStore.getState().screenConditions[SCREEN]).toBeDefined())
  return shown
}

/** 이 화면이 든 카드 「공정 필터」 값(고른 공정). */
const pickCard = (...processes: string[]) =>
  act(() => screenValues.getState().set(screenValueKey(SCREEN, 'conditions'), { revision: 'r1', values: { ...EMPTY_CONDITIONS, processes } }))
const params = (url: string) => new URL(url, 'http://x').searchParams
const pressField = () => {
  const field = document.createElement('button')
  field.dataset.key = 'sidebar_process_field'
  document.body.append(field)
  fireEvent.click(field)
}

describe('표준 목표 — 공용 공정은 주차 표 · CSV 만 좁힌다', () => {
  it('질의에는 카드 값(processes)과 따로 싣고, 리비전 저장에 실을 공정은 카드 값 그대로다', async () => {
    act(() => sharedProcessStore.getState().publishFromHome(['Mold'], [...OPTIONS, 'PMC']))
    await mount()
    const query = params(asked.at(-1) ?? '')
    expect([query.getAll('process'), query.get('origin'), query.has('processes')]).toEqual([['Mold'], 'HOME', false])
    await waitFor(() => expect(readStandardTargetPreset('r1')).not.toBeNull())
    expect(readStandardTargetPreset('r1')?.processes).toEqual([])
    expect(screenValues.getState().values[screenValueKey(SCREEN, 'conditions')]).toMatchObject({ values: { processes: null } })
  })

  it('CSV 주소는 공용 공정을 싣고 붙여넣기 양식 주소는 카드 값만 싣는다 — 질의 키에도 따로 든다', () => {
    const shared = { processes: ['Mold', 'DA'], origin: '산출 결과' }
    expect(params(weeklyCsvHref(SOURCE, EMPTY_CONDITIONS, shared)).getAll('process')).toEqual(['Mold', 'DA'])
    expect(params(templateCsvHref(SOURCE, EMPTY_CONDITIONS)).has('process')).toBe(false)
    expect(targetKey(SOURCE, EMPTY_CONDITIONS, shared)).not.toEqual(targetKey(SOURCE, EMPTY_CONDITIONS))
  })

  it('화면의 「CSV 내려받기」 는 지금 걸린 공용 공정을 싣는다 — 화면 표만 좁고 파일은 전체인 일이 없다', async () => {
    act(() => sharedProcessStore.getState().set(['Mold'], 'HOME'))
    const shown = await mount()
    const link = () => params(shown.getByTestId('stc-weekly-csv').getAttribute('href') ?? '')
    expect([link().getAll('process'), link().has('processes')]).toEqual([['Mold'], false])
    act(() => sharedProcessStore.getState().clear())
    await waitFor(() => expect(link().getAll('process')).toEqual([]))
  })

  it('조회 조건 줄 끝에 「공정」 줄을 알리고 바깥 틀 표지가 읽는 선택지를 적는다', async () => {
    act(() => sharedProcessStore.getState().set(['Mold', 'PMC'], '산출 결과'))
    await mount()
    const rows = appStore.getState().screenConditions[SCREEN]?.conditions.rows ?? []
    expect(rows.map((row) => row.slug)).toEqual(['period', 'process'])
    expect(markOf(sharedProcessStore.getState(), SCREEN)).toMatchObject({ on: true, inside: ['Mold'], missing: ['PMC'] })
  })

  it('이 값이 결과를 바꾸지 않는 본문(로직 분석 · 가용대수 없음)에는 「공정」 줄을 세우지 않는다 — 선택지는 그대로 적어 바깥 틀 표지는 화면 단위다', async () => {
    act(() => sharedProcessStore.getState().set(['Mold'], 'HOME'))
    const shown = await mount()
    const slugs = () => appStore.getState().screenConditions[SCREEN]?.conditions.rows.map((row) => row.slug)
    expect(slugs()).toEqual(['period', 'process'])
    for (const metric of ['로직 분석', '가용대수']) {
      fireEvent.click(shown.getByRole('button', { name: metric }))
      await waitFor(() => expect(slugs()).toEqual(['period']))
      act(() => pressField())
      expect(shown.container.querySelector('dialog.calc-picker')).toBeNull()
      expect(sharedProcessStore.getState().drawn['표준 목표']?.options).toEqual(OPTIONS)
      fireEvent.click(shown.getByRole('button', { name: '대당 일 Capa' }))
      await waitFor(() => expect(slugs()).toEqual(['period', 'process']))
    }
  })

  it('판 「적용」 은 다른 화면으로도 보내고 카드 값은 건드리지 않는다 — 이 화면에 없는 공정은 남는다', async () => {
    act(() => sharedProcessStore.getState().set(['PMC'], 'HOME'))
    const shown = await mount()
    act(() => pressField())
    fireEvent.click(shown.getByRole('option', { name: 'DA' }))
    fireEvent.click(shown.getByRole('button', { name: /적용/ }))
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['DA', 'PMC'], origin: '표준 목표' })
    await waitFor(() => expect(params(asked.at(-1) ?? '').getAll('process')).toEqual(['DA', 'PMC']))
    expect(params(asked.at(-1) ?? '').has('processes')).toBe(false)
  })
})

describe('판 「전체」', () => {
  it('모든 화면의 공정 거름을 지우고 닫는다 — 카드 값은 그대로다', async () => {
    pickCard('DA', 'Mold')
    act(() => sharedProcessStore.getState().set(['Mold', 'PMC'], 'HOME'))
    const shown = await mount()
    act(() => pressField())
    fireEvent.click(shown.getByRole('button', { name: /전체/ }))
    expect(sharedProcessStore.getState()).toMatchObject({ values: [], origin: '' })
    expect(shown.container.querySelector('dialog.calc-picker')).toBeNull()
    await waitFor(() => expect(params(asked.at(-1) ?? '').has('process')).toBe(false))
    expect(params(asked.at(-1) ?? '').get('processes')).toBe('["DA","Mold"]')
  })
})

describe('판의 공정을 모두 켠 「적용」', () => {
  const turnAllOn = (shown: Awaited<ReturnType<typeof mount>>) => {
    act(() => pressField())
    for (const tile of shown.getAllByRole('option')) if (tile.getAttribute('aria-selected') !== 'true') fireEvent.click(tile)
    fireEvent.click(shown.getByRole('button', { name: /적용/ }))
  }

  it('카드가 일부만 골랐으면 켠 공정을 그대로 보낸다 — 카드 밖 공정도 남는다', async () => {
    pickCard('DA', 'Mold')
    act(() => sharedProcessStore.getState().set(['Mold', 'Saw'], 'HOME'))
    const shown = await mount()
    turnAllOn(shown)
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['DA', 'Mold', 'Saw'], origin: '표준 목표' })
  })

  it('고른 공용 공정이 없을 때도 「적용」 이 잠기지 않고 켠 공정을 보낸다', async () => {
    pickCard('DA', 'Mold')
    const shown = await mount()
    turnAllOn(shown)
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['DA', 'Mold'], origin: '표준 목표' })
  })

  it('카드가 전체면 모두 켬은 「전체」 다 — 이 화면 몫을 지운다', async () => {
    act(() => sharedProcessStore.getState().set(['Mold'], 'HOME'))
    const shown = await mount()
    turnAllOn(shown)
    expect(sharedProcessStore.getState().values).toEqual([])
  })
})

describe('카드 「공정 필터」 — 한 줄 값 칸 + 고르기 판', () => {
  it('고르는 동안은 초안이고 「적용」 이 카드 값만 바꾼다 — 값 칸은 처음 고른 공정 + 「외 n개」, 공용 공정은 그대로', async () => {
    act(() => sharedProcessStore.getState().publishFromHome(['Mold'], [...OPTIONS, 'PMC']))
    const shown = await mount()
    const cell = () => document.querySelector<HTMLButtonElement>('[data-key="stc-filter"] > button')
    await waitFor(() => expect(cell()?.textContent).toContain('전체 공정'))
    fireEvent.click(cell() as HTMLButtonElement)
    const panel = document.querySelector('[data-key="stc-filter"] .shk-popover-panel') as HTMLElement
    for (const name of ['DA', 'Saw']) fireEvent.click([...panel.querySelectorAll<HTMLButtonElement>('.shk-tile')].find((tile) => tile.textContent === name) as HTMLButtonElement)
    expect(params(asked.at(-1) ?? '').has('processes')).toBe(false)
    fireEvent.click(shown.getByRole('button', { name: /적용/ }))
    await waitFor(() => expect(cell()?.textContent).toContain('DA 외 1개'))
    const query = params(asked.at(-1) ?? '')
    expect([query.get('processes'), query.getAll('process')]).toEqual(['["DA","Saw"]', ['Mold']])
    expect(readStandardTargetPreset('r1')?.processes).toEqual(['DA', 'Saw'])
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['Mold'], origin: 'HOME' })
  })
})

describe('멈춘 회차', () => {
  it('잠긴 줄은 그린 선택지로 적지 않고, 눌러도 판이 뜨지 않는다', async () => {
    const before = globalThis.fetch
    vi.stubGlobal('fetch', async (input: RequestInfo | URL) => {
      const body = (await (await before(input)).json()) as { data: { view: Record<string, unknown> } }
      const view = { body: { kind: 'error' }, process: { row: { slug: 'process', name: '공정', status: null, value: '계산 멈춤', pending: false, disabled: true, options: [], texts: [], selected: [] }, options: [], picker: PICKER } }
      return new Response(JSON.stringify({ ...body, data: { ...body.data, view } }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
    })
    const shown = await mount()
    expect(appStore.getState().screenConditions[SCREEN]?.conditions.rows.at(-1)).toMatchObject({ value: '계산 멈춤', disabled: true })
    expect(sharedProcessStore.getState().drawn['표준 목표']).toBeUndefined()
    act(() => pressField())
    expect(shown.container.querySelector('dialog')).toBeNull()
  })
})
