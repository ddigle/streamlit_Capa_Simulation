// Purpose: 시험 — 공용 KPI 칸(규격 K10): 화면 KPI 자리가 한 부품을 쓰고(.capa-metric JSX 사본 0), 판정 칸은 색과 함께 「■ 부족」 글자, 비교는 최대 셋 · 앞 달 ▲▼ 는 유불리 tone(판정 3색 아님), 꺾은선은 대체 글만 · 좁으면 꺾은선만 숨고, st.metric 꼴 자리는 그 꼴 그대로, 규격 겉은 단위 · 갈 곳 · 둘째 값 · 곁 자리를 싣고 왼쪽 색 띠가 없다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { KpiCard, Sparkline, type KpiData } from './KpiCard.tsx'

afterEach(cleanup)

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/kit/'))
const CSS = fs.readFileSync(`${src}/styles/screens.css`, 'utf8')

function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

const MINUS = '−'
const LOWEST: KpiData = {
  label: '최저 확보율',
  value: '93.8%',
  tone: 'critical',
  note: '28.02',
  verdict: { text: '부족', tone: 'shortage' },
  compare: [
    { label: '앞 달 대비', value: `${MINUS}7.5%`, mark: '▼', tone: 'increase' },
    { label: '확보 기준 대비', value: `${MINUS}16.3%` },
    { label: '경고 기준 대비', value: `${MINUS}6.2%` },
  ],
  spark: { points: [[0, 0.2], [0.5, 1], [1, 0.4]], goal: 0.1, alt: '26.01–26.03 달별 확보율 꺾은선' },
}

describe('공용 KPI 칸 — 화면 자리가 한 부품', () => {
  // 개편 전 KPI JSX 일곱 자리 + 필요 단축 일정 요약 넷(views-19 landing). 공정 Capa 상세 지표 넷은 한 줄 값 띠로 옮겼다(D3-Q5 줄 1 다 —
  // ui/ValueBand · screens/process_capa_detail/band.test.tsx), 필요 단축 일정 요약 넷도 값 띠로(D3-Q5 줄 2 — required_shortening/kpiSurface.test.tsx).
  const SITES = [
    'screens/static_capa/index.tsx',
    'screens/constraint_simulation/index.tsx',
    'screens/required_shortening/qual.tsx',
    'screens/standard_target_capa/views.tsx',
    'screens/available_equipment_status/SummaryMore.tsx',
    'ui/stlike/stlike.tsx',
  ]
  it.each(SITES)('%s 는 KpiCard 를 부르고 지표 칸 JSX 사본이 없다', (file) => {
    const source = fs.readFileSync(`${src}/${file}`, 'utf8')
    expect(source).toMatch(/import \{[^}]*\bKpiCard\b[^}]*\} from '[./]+(?:ui\/)?kit\/KpiCard\.tsx'/)
    for (const name of ['capa-metric-label', 'capa-metric-value', 'stc-metric-label', 'stl-metric-label', 'shk-kpi-label']) {
      expect(source.includes(`className="${name}`)).toBe(false)
    }
    expect(/className="capa-metric[" ]/.test(source)).toBe(false)
  })
})

describe('판정 칸 — 색과 함께 글자', () => {
  it('판정 글자는 「■ 부족」 — 네모는 꾸밈(aria-hidden), 낱말이 뜻을 나른다', () => {
    const view = render(<KpiCard look="card" item={LOWEST} dataKey="kpi_0" />)
    const verdict = view.container.querySelector('.capa-metric-verdict') as HTMLElement
    expect(verdict.dataset.verdict).toBe('shortage')
    expect(verdict.textContent).toBe('■부족')
    expect(verdict.querySelector('[aria-hidden=true]')?.textContent).toBe('■')
    // 색 변수를 빼도(스타일 없이) 값 곁 글자로 읽힌다.
    expect(view.container.querySelector('[data-verdict-row]')?.textContent).toBe('93.8%■부족')
    // 판정 칸의 네모 색은 판정 토큰.
    expect(rule(CSS, ".capa-metric-verdict[data-verdict='shortage'] .capa-metric-verdict-mark").color).toBe('var(--capa-status-shortage)')
    expect(rule(CSS, ".capa-metric-verdict[data-verdict='warning'] .capa-metric-verdict-mark").color).toBe('var(--capa-status-warning)')
  })

  it('판정이 없는 칸(건수 · 원인)은 값 + 회색 줄만 — 판정 글자 · 비교 줄 없음', () => {
    const view = render(<KpiCard look="card" item={{ label: '미달 공정', value: '3개', tone: 'attention' }} />)
    expect(view.container.querySelector('.capa-metric-verdict')).toBeNull()
    expect(view.container.querySelector('.capa-metric-compare')).toBeNull()
    expect(view.container.querySelector('.capa-metric-value')?.textContent).toBe('3개')
    expect(view.container.querySelector('.capa-metric')?.getAttribute('data-tone')).toBe('attention')
  })
})

describe('비교 셋 · 방향', () => {
  it('비교는 앞 달 · 확보 기준 · 경고 기준 셋까지(넷째는 그리지 않음)', () => {
    const item = { ...LOWEST, compare: [...(LOWEST.compare ?? []), { label: '넷째', value: '+1.0%' }] }
    const view = render(<KpiCard look="card" item={item} />)
    const lines = [...view.container.querySelectorAll('.capa-metric-compare li')].map((li) => li.textContent)
    expect(lines).toEqual([`앞 달 대비 ▼ ${MINUS}7.5%`, `확보 기준 대비 ${MINUS}16.3%`, `경고 기준 대비 ${MINUS}6.2%`])
  })

  it('앞 달 대비는 ▲▼ · 부호 글이 남고(색 없이도 읽힘) tone 은 유불리 — 칠은 판정 3색 토큰을 쓰지 않음', () => {
    const view = render(<KpiCard look="card" item={LOWEST} />)
    const delta = view.container.querySelector('.capa-delta[data-tone]') as HTMLElement
    expect(delta.dataset.tone).toBe('increase')
    expect(delta.textContent).toBe(`▼ ${MINUS}7.5%`)
    const worse = rule(CSS, ".capa-delta[data-tone='increase']").color ?? ''
    const better = rule(CSS, ".capa-delta[data-tone='accent']").color ?? ''
    expect(worse).toBe('var(--capa-delta-increase)')
    expect(better).toBe('var(--capa-accent)')
    for (const color of [worse, better]) expect(color).not.toMatch(/status-(shortage|warning|secure)/)
  })
})

describe('뒤 옅은 꺾은선', () => {
  it('꺾은선은 모양만 — 값 글자 · 풍선 · title 없이 대체 글(role=img)', () => {
    const view = render(<KpiCard look="card" item={LOWEST} />)
    const svg = view.container.querySelector('svg.capa-metric-spark') as SVGElement
    expect(svg.getAttribute('role')).toBe('img')
    expect(svg.getAttribute('aria-label')).toBe('26.01–26.03 달별 확보율 꺾은선')
    expect(svg.querySelector('text')).toBeNull()
    expect(svg.querySelector('title')).toBeNull()
    expect(view.container.querySelector('.capa-tip')).toBeNull()
  })

  it('칸 폭이 문턱 아래면 꺾은선만 숨는다 — 그릇이 컨테이너, 값 · 판정 글자 규칙은 숨기지 않음', () => {
    expect(rule(CSS, '.capa-metric-spark-box')['container-type']).toBe('inline-size')
    expect(rule(CSS, '.capa-metric-spark-box').position).toBe('absolute')
    const query = /@container \(max-width: (\d+)px\) \{\s*\.capa-metric-spark \{\s*display: none;\s*\}\s*\}/.exec(CSS)
    expect(query).not.toBeNull()
    expect(CSS).not.toMatch(/@container[^{]*\{[^}]*\.capa-metric-(verdict|number|value)/)
    // 칸 자체는 컨테이너가 아니다(내용 폭으로 줄을 바꾸는 지금 꼴 그대로 — 잘리지 않음).
    expect(rule(CSS, '.capa-metric')['container-type']).toBeUndefined()
    expect(rule(CSS, '.capa-metric')['min-width']).toBe('min-content')
  })

  it('좁은 창에서 값 · 글자가 잘리지 않고 줄을 바꾼다(값 줄은 감김, 낱말은 끊기지 않음)', () => {
    expect(rule(CSS, '.capa-metric-value[data-verdict-row]')['flex-wrap']).toBe('wrap')
    expect(rule(CSS, '.capa-metric-number')['white-space']).toBe('nowrap')
    expect(rule(CSS, '.capa-metric-verdict')['white-space']).toBe('nowrap')
    expect(rule(CSS, '.capa-metric-compare')['white-space']).toBe('nowrap')
  })

  it('필요 단축 누적 진척 띠는 같은 꺾은선 부품을 제 크기 · 이름으로 부른다', () => {
    const view = render(<Sparkline spark={LOWEST.spark as NonNullable<KpiData['spark']>} width={150} height={32} className="shk-cum-spark" />)
    const svg = view.container.querySelector('svg') as SVGElement
    expect(svg.getAttribute('class')).toBe('shk-cum-spark')
    expect(svg.getAttribute('width')).toBe('150')
    expect(svg.querySelector('line')?.getAttribute('stroke-dasharray')).toBe('3 3')
  })
})

describe('st.metric 꼴 자리 — 같은 부품 · 꼴 그대로', () => {
  it('stl(가져오기 창 · 시프트 판)은 stl-metric 이름만', () => {
    const view = render(<KpiCard item={{ label: '바꾸기 전', value: '3' }} look="stl" />)
    const root = view.container.firstElementChild as HTMLElement
    expect(root.className).toBe('stl-metric')
    expect([...root.children].map((child) => child.className)).toEqual(['stl-metric-label', 'stl-metric-value'])
  })

  it('stc(표준 목표)는 stc-metric 이름 · 시험 표지', () => {
    const view = render(<KpiCard item={{ label: '목표', value: '1,200' }} look="stc" testId="stc-metric" />)
    const root = view.container.firstElementChild as HTMLElement
    expect(root.className).toBe('stc-metric')
    expect(root.dataset.testid).toBe('stc-metric')
  })
})

describe('규격 겉', () => {
  const KIT = fs.readFileSync(`${src}/ui/kit/kpiCard.css`, 'utf8')

  it('이름(조건 글) · 값 · 단위 · 판정 네모 · 회색 줄이 차례로 서고, 큰 값은 갈 곳을 여는 링크다', () => {
    const open = vi.fn<() => void>()
    const view = render(
      <KpiCard
        dataKey="kpi_demo"
        item={{ label: '부족 호기', aside: '(목표 110%)', value: '1,240', unit: '대', tone: 'critical', verdict: { text: '부족', tone: 'shortage' }, notes: ['26.12', '27.01'] }}
        link={{ href: '/process_capa_detail', onOpen: open }}
      />,
    )
    const card = view.container.querySelector('[data-key=kpi_demo]') as HTMLElement
    expect([...card.children].map((child) => [child.className, child.textContent])).toEqual([
      ['kit-kpi-label', '부족 호기 (목표 110%)'],
      ['kit-kpi-value', '1,240대■부족'],
      ['kit-kpi-note', '26.12'],
      ['kit-kpi-note', '27.01'],
    ])
    const link = view.getByRole('link', { name: '부족 호기 1,240대 열기' })
    expect(link.getAttribute('href')).toBe('/process_capa_detail')
    // 새 탭으로 여는 누름(Ctrl)은 브라우저 몫, 보통 누름은 앱 안에서 연다.
    fireEvent.click(link, { ctrlKey: true })
    expect(open).not.toHaveBeenCalled()
    fireEvent.click(link)
    expect(open).toHaveBeenCalledTimes(1)
  })

  it('둘째 값은 같은 칸에 이어 서고, 곁 자리를 주면 이름 · 값(둘째 값까지)이 한 묶음으로 왼쪽에 선다', () => {
    const view = render(<KpiCard item={{ label: '호기 변동', value: <b>개선 2</b> }} more={[{ label: '신규 투자', value: '6', unit: '대' }]} beside={<i>막대</i>} />)
    const card = view.container.firstElementChild as HTMLElement
    expect([...card.children].map((child) => [child.className, child.textContent])).toEqual([
      ['kit-kpi-figure', '호기 변동개선 2신규 투자6대'],
      ['', '막대'],
    ])
    expect([...(card.firstElementChild?.children ?? [])].map((child) => child.className)).toEqual(['kit-kpi-label', 'kit-kpi-line', 'kit-kpi-label', 'kit-kpi-value'])
  })

  it('왼쪽 상태색 띠가 없고 판정 색은 네모에만 선다 — 큰 값 · 회색 줄은 글 색', () => {
    const colored = [...KIT.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{([^}]*)\}/g)].filter((match) => /--t-status-/.test(match[2] ?? '')).map((match) => (match[1] ?? '').trim())
    expect(colored.every((selector) => selector.endsWith('.kit-verdict-mark'))).toBe(true)
    expect(KIT).not.toContain('data-tone')
    expect(rule(KIT, '.kit-kpi').color).toBe('var(--t-text)')
    expect(rule(KIT, '.kit-kpi')['box-shadow']).toBeUndefined()
  })
})
