// Purpose: 시험 — HOME 「Capa 요약」 글 표지(SummaryNote): 링크 낱말은 점선 밑줄 단추 · 올리면 그 칸 값 풍선 · 누르면 월 칸 가로 자리 = 달 칸 번호 × 칸 폭 · 세로는 SectionRail.landing 자리(상세 B/N 접힌 순위면 펼친 뒤 그 줄을 보이는 몫 가운데로), 달 · 퍼센트 굵게 · 「부족」 판정 글자, 표지가 없으면 지금 DOM 그대로.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { readScreenValue, screenValues, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { landing } from '../../ui/SectionRail.tsx'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { BN_UNFOLD, type FoldBlock } from './BottleneckFold.tsx'
import { homeRail } from './rail.ts'
import { SummaryNote, summaryTipText, type SummaryLinkSpan, type SummarySpans } from './SummaryNote.tsx'
import { SCREEN, type Sections } from './types.ts'

vi.mock('../../ui/SectionRail.tsx', async (importOriginal) => {
  const real = await importOriginal<typeof import('../../ui/SectionRail.tsx')>()
  return { ...real, landing: vi.fn<typeof real.landing>(real.landing) }
})

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/summary.css`, 'utf8')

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

const SECTIONS: Sections = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정 확보율', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const RAIL = homeRail(SECTIONS)
const MONTH_WIDTH = 100
const TEXT = '26.12 Pre B/D 점검 · 나머지 글'
const LINK: SummaryLinkSpan = {
  start: 0,
  end: 13,
  kind: 'link',
  month: '26.12',
  process: 'Pre B/D',
  section: 'key_process',
  m: 3,
  tip: { rate: '96%', verdict: 'shortage', word: '부족', avail: '12.0대', need: '12.5대' },
}
const SPANS: SummarySpans = { items: [LINK] }

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(Date.now() + 7_200_000)
  vi.mocked(landing).mockClear()
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

/** 본문 그릇(.capa-screen) · 레일 틀 · HOME 판(월 칸 상자 · 구획 머리 줄 · 짝 빈 칸)을 세우고 그 안에 요약 글을 그린다. */
function screen(text: string, spans: SummarySpans | undefined) {
  const view = render(
    <div className="capa-screen">
      <div className="capa-rail-frame">
        <div className="capa-home">
          <SummaryNote text={text} spans={spans} rail={RAIL} monthWidth={MONTH_WIDTH} />
          <div data-key="production_lob_month_scroll" />
          <div data-key="key_process_title_row" />
          <div data-key="key_process_title_spacer" />
        </div>
      </div>
    </div>,
  )
  const box = view.container.querySelector('.capa-screen') as HTMLElement
  const months = view.container.querySelector('[data-key=production_lob_month_scroll]') as HTMLElement
  const spacer = view.container.querySelector('[data-key=key_process_title_spacer]') as HTMLElement
  const calls = { box: [] as ScrollToOptions[], months: [] as ScrollToOptions[] }
  box.scrollTo = ((options: ScrollToOptions) => {
    calls.box.push(options)
  }) as typeof box.scrollTo
  months.scrollTo = ((options: ScrollToOptions) => {
    calls.months.push(options)
    months.scrollLeft = options.left ?? months.scrollLeft
  }) as typeof months.scrollTo
  return { view, box, months, spacer, calls }
}

/** 글 칸의 보이는 글(숨은 풍선 글 뺌). */
function shownText(note: Element): string {
  const copy = note.cloneNode(true) as Element
  copy.querySelectorAll('[role=tooltip]').forEach((tip) => tip.remove())
  return copy.textContent ?? ''
}

describe('「Capa 요약」 글 표지 — 링크 낱말', () => {
  it('표지가 없으면(덩이 없음 · 빈 목록) 지금 DOM 그대로 — 글 한 덩이', () => {
    const now = render(<div className="capa-summary-note">{TEXT}</div>).container.innerHTML
    cleanup()
    for (const spans of [undefined, { items: [] }]) {
      const view = render(<SummaryNote text={TEXT} spans={spans} rail={RAIL} monthWidth={MONTH_WIDTH} />)
      expect(view.container.innerHTML).toBe(now)
      cleanup()
    }
  })

  it('링크 낱말은 글 그대로 단추에 점선 밑줄 표지 — 나머지 글은 그대로', () => {
    const { view } = screen(TEXT, SPANS)
    const note = view.container.querySelector('.capa-summary-note') as HTMLElement
    const link = note.querySelector('button.capa-summary-link') as HTMLButtonElement
    expect(link.type).toBe('button')
    expect(link.textContent).toBe('26.12 Pre B/D')
    expect(shownText(note)).toBe(TEXT)
    expect(rule(CSS, '.capa-summary-link')['text-decoration']).toBe('underline dotted var(--capa-text-muted)')
    expect(rule(CSS, '.capa-summary-link').font).toBe('inherit')
  })

  it('올리면 공용 풍선에 그 칸 값 — 「달 · 공정 — 확보율 · 판정 · 가용 · 소요」', () => {
    const { view } = screen(TEXT, SPANS)
    const link = view.container.querySelector('.capa-summary-link') as HTMLButtonElement
    fireEvent.pointerEnter(link, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
    })
    const tip = document.getElementById(link.getAttribute('aria-describedby') ?? '') as HTMLElement
    expect(tip.classList.contains('capa-tip')).toBe(true)
    expect(tip.hidden).toBe(false)
    expect(tip.textContent).toBe('26.12 · Pre B/D — 확보율 96% · ■부족 · 가용 12.0대 · 소요 12.5대')
    // 판정은 KPI 칸과 같은 판정 글자 — 네모는 꾸밈, 낱말이 뜻을 나른다.
    const mark = tip.querySelector('.capa-metric-verdict') as HTMLElement
    expect(mark.dataset.verdict).toBe('shortage')
    expect(mark.querySelector('[aria-hidden=true]')?.textContent).toBe('■')
  })

  it('풍선 몸과 맨 글(summaryTipText)은 한 곳에서 지어 같은 글 — 판정 네모만 다르다(확보율 · 판정이 빈 칸도)', () => {
    const tips = [LINK.tip, { ...LINK.tip, rate: null }, { ...LINK.tip, verdict: null, word: null }, { ...LINK.tip, verdict: null }]
    for (const tip of tips) {
      const item: SummaryLinkSpan = { ...LINK, tip }
      const { view } = screen(TEXT, { items: [item] })
      const link = view.container.querySelector('.capa-summary-link') as HTMLButtonElement
      const bubble = document.getElementById(link.getAttribute('aria-describedby') ?? '') as HTMLElement
      expect((bubble.textContent ?? '').replace('■', '')).toBe(summaryTipText(item))
      expect(bubble.querySelectorAll('.capa-metric-verdict').length).toBe(tip.verdict && tip.word ? 1 : 0)
      cleanup()
    }
  })

  it('누르면 월 칸 가로 자리 = 달 칸 번호 × 칸 폭, 세로는 구획 짝 빈 칸을 landing 자리로 — 굴림만(깜빡임 · 테 없음)', () => {
    const { view, box, months, spacer, calls } = screen(TEXT, SPANS)
    Object.defineProperty(box, 'scrollTop', { configurable: true, value: 100 })
    box.getBoundingClientRect = () => ({ top: 50 }) as DOMRect
    spacer.getBoundingClientRect = () => ({ top: 500 }) as DOMRect
    vi.mocked(landing).mockReturnValueOnce(33)
    const link = view.container.querySelector('.capa-summary-link') as HTMLButtonElement
    fireEvent.click(link)
    expect(calls.months).toEqual([{ left: LINK.m * MONTH_WIDTH, behavior: 'smooth' }])
    expect(months.scrollLeft).toBe(300)
    const head = view.container.querySelector('[data-key=key_process_title_row]')
    expect(vi.mocked(landing)).toHaveBeenCalledWith(box, head)
    expect(calls.box).toEqual([{ top: 100 + 500 - 50 - 33, behavior: 'smooth' }])
    // 도착 표지 없음 — 누른 뒤에도 판 DOM 에 새 칸 · 속성이 서지 않는다.
    expect(view.container.querySelector('[data-arrived], [data-flash]')).toBeNull()
  })

  it('키보드 초점으로 뜬 풍선은 누르면(Enter) 닫힌다 — 굴려 표지가 창 밖으로 나간 뒤 그 자리에 남지 않는다', () => {
    const { view, calls } = screen(TEXT, SPANS)
    const link = view.container.querySelector('.capa-summary-link') as HTMLButtonElement
    fireEvent.keyDown(document.body, { key: 'Tab' })
    act(() => link.focus())
    const tip = document.getElementById(link.getAttribute('aria-describedby') ?? '') as HTMLElement
    expect(tip.hidden).toBe(false)
    fireEvent.click(link)
    expect(tip.hidden).toBe(true)
    expect(calls.months).toEqual([{ left: LINK.m * MONTH_WIDTH, behavior: 'smooth' }])
    // 초점은 그대로 단추에 남아도 풍선은 다시 서지 않는다.
    act(() => {
      vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS * 2)
    })
    expect(document.activeElement).toBe(link)
    expect(tip.hidden).toBe(true)
  })

  it('움직임 줄이기면 곧바로 옮긴다 · 레일에 없는 구획이면 가로만', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query, addEventListener() {}, removeEventListener() {} }))
    const { view, calls } = screen(TEXT, { items: [{ ...LINK, section: 'nowhere' }] })
    fireEvent.click(view.container.querySelector('.capa-summary-link') as HTMLButtonElement)
    expect(calls.months).toEqual([{ left: 300, behavior: 'auto' }])
    expect(calls.box).toEqual([])
  })

  it('자리는 코드 포인트 차례 — 앞에 이모지가 있어도 링크 글이 맞고, 어긋난 자리는 건너뛰어 글을 잃지 않는다', () => {
    const text = `🙂 ${TEXT}`
    const { view } = screen(text, {
      items: [
        { ...LINK, start: 2, end: 15 },
        { ...LINK, start: 10, end: 20 },
        { ...LINK, start: 30, end: 90 },
      ],
    })
    const note = view.container.querySelector('.capa-summary-note') as HTMLElement
    const links = [...note.querySelectorAll('.capa-summary-link')].map((link) => link.textContent)
    expect(links).toEqual(['26.12 Pre B/D'])
    expect(shownText(note)).toBe(text)
  })
})

describe('「Capa 요약」 링크 — 상세 B/N 접힌 순위(NB-HOME-LINK 나)', () => {
  // 서버 접는 자리 — 머리 40 · 줄 29 · 10위까지 접음 · 20위까지.
  const FOLD: FoldBlock = { head: 40, row: 29, fold_rank: 10, ranks: 20, height: 330 }
  const DEEP: SummaryLinkSpan = { ...LINK, section: 'bottleneck', process: 'PMC', rank: 15 }

  /** 접기 그릇 짝(라벨 칸) — 펼침 화면 값을 따라 data-open 이 바뀐다(굴릴 때 펼침이 이미 그려졌는지 본다). */
  function Frame() {
    const [open] = useScreenValue(SCREEN, BN_UNFOLD, false)
    return <div className="capa-home-bn-fold" data-side="labels" data-open={open ? 'yes' : 'no'} />
  }

  /** 접힌 판은 이미 굴림 끝(scrollTop 1244) — 본문 그릇 위 84 · 높이 816, 접기 그릇 위 483, 상세 B/N 짝 빈 칸 위 450. 구획 제목 띠는
   *  붙는 꼴(sticky) · 높이 40 이 기본이고, band 가 null 이면 붙지 않는 띠(굴려 지나감)다. */
  function deepScreen(item: SummaryLinkSpan, fold: FoldBlock | undefined, band: number | null = 40) {
    const view = render(
      <div className="capa-screen">
        <div className="capa-rail-frame">
          <div className="capa-home">
            <SummaryNote text={TEXT} spans={{ items: [item] }} rail={RAIL} monthWidth={MONTH_WIDTH} fold={fold} />
            <div data-key="production_lob_month_scroll" />
            <div data-key="bottleneck_title_row" />
            <div data-key="bottleneck_title_spacer" />
            <Frame />
          </div>
        </div>
      </div>,
    )
    const box = view.container.querySelector('.capa-screen') as HTMLElement
    const months = view.container.querySelector('[data-key=production_lob_month_scroll]') as HTMLElement
    const frame = view.container.querySelector('.capa-home-bn-fold') as HTMLElement
    const spacer = view.container.querySelector('[data-key=bottleneck_title_spacer]') as HTMLElement
    const calls = { box: [] as (ScrollToOptions & { open?: string | undefined })[], months: [] as ScrollToOptions[] }
    box.scrollTo = ((options: ScrollToOptions) => {
      calls.box.push({ ...options, open: frame.dataset.open })
    }) as typeof box.scrollTo
    months.scrollTo = ((options: ScrollToOptions) => {
      calls.months.push(options)
    }) as typeof months.scrollTo
    Object.defineProperty(box, 'scrollTop', { configurable: true, value: 1244 })
    Object.defineProperty(box, 'clientHeight', { configurable: true, value: 816 })
    box.getBoundingClientRect = () => ({ top: 84 }) as DOMRect
    frame.getBoundingClientRect = () => ({ top: 483 }) as DOMRect
    spacer.getBoundingClientRect = () => ({ top: 450 }) as DOMRect
    const head = view.container.querySelector('[data-key=bottleneck_title_row]') as HTMLElement
    head.getBoundingClientRect = () => ({ top: 410, height: band ?? 40 }) as DOMRect
    if (band !== null) head.style.position = 'sticky'
    const press = () => {
      vi.mocked(landing).mockReturnValueOnce(60)
      fireEvent.click(view.container.querySelector('.capa-summary-link') as HTMLButtonElement)
    }
    return { view, box, calls, press }
  }

  const unfolded = () => readScreenValue(SCREEN, BN_UNFOLD, false)
  // 15위 줄 가운데 483 + 40 + 14.5 × 29 = 943.5 → 붙는 자리(60)에 붙은 구획 제목 띠(40) 밑 보이는 몫 가운데
  // 84 + 60 + 40 + (816 − 60 − 40) / 2 = 542 에.
  const CENTER_15 = 1244 + 943.5 - 542

  beforeEach(() => screenValues.setState({ values: {} }))

  it('11위 아래 칸이면 펼친 뒤(굴릴 때 이미 펼침) 그 순위 줄이 보이는 몫 가운데 오게 내려간다 — 펼침은 펼치기 단추와 같은 화면 값', () => {
    const { view, box, calls, press } = deepScreen(DEEP, FOLD)
    press()
    expect(unfolded()).toBe(true)
    expect(calls.box).toEqual([{ top: CENTER_15, behavior: 'smooth', open: 'yes' }])
    expect(calls.months).toEqual([{ left: DEEP.m * MONTH_WIDTH, behavior: 'smooth' }])
    const head = view.container.querySelector('[data-key=bottleneck_title_row]')
    expect(vi.mocked(landing)).toHaveBeenCalledWith(box, head)
    expect(view.container.querySelector('[data-arrived], [data-flash]')).toBeNull()
  })

  it('이미 펼쳤어도 11위 아래 칸이면 그 줄 가운데로 — 펼침은 그대로', () => {
    writeScreenValue(SCREEN, BN_UNFOLD, true)
    const { calls, press } = deepScreen(DEEP, FOLD)
    press()
    expect(unfolded()).toBe(true)
    expect(calls.box).toEqual([{ top: CENTER_15, behavior: 'smooth', open: 'yes' }])
  })

  it('구획 제목 띠가 붙지 않는 꼴이면 띠 높이를 빼지 않는다 — 붙는 자리(landing) 밑 보이는 몫 가운데로', () => {
    const { calls, press } = deepScreen(DEEP, FOLD, null)
    press()
    // 84 + 60 + (816 − 60) / 2 = 522.
    expect(calls.box).toEqual([{ top: 1244 + 943.5 - 522, behavior: 'smooth', open: 'yes' }])
  })

  it('1 – 10위 칸 · 순위 없는 옛 응답 · 접기 덩이 없음은 지금과 같다 — 구획 짝 빈 칸을 landing 자리로, 펼치지 않음', () => {
    for (const [item, fold] of [
      [{ ...DEEP, rank: 10 }, FOLD],
      [{ ...DEEP, rank: undefined }, FOLD],
      [{ ...DEEP, rank: null }, FOLD],
      [DEEP, undefined],
      [DEEP, { ...FOLD, ranks: 10 }],
    ] as const) {
      const { calls, press } = deepScreen(item, fold)
      press()
      expect(unfolded()).toBe(false)
      expect(calls.box).toEqual([{ top: 1244 + 450 - 84 - 60, behavior: 'smooth', open: 'no' }])
      cleanup()
    }
  })

  it('다른 구획 링크는 순위가 있어도 펼치지 않는다', () => {
    const { view, calls } = deepScreen({ ...DEEP, section: 'key_process' }, FOLD)
    fireEvent.click(view.container.querySelector('.capa-summary-link') as HTMLButtonElement)
    expect(unfolded()).toBe(false)
    // 판에 주요공정 머리가 없어 가로만 — 펼침 · 세로 굴림 없음.
    expect(calls.box).toEqual([])
    expect(vi.mocked(landing)).not.toHaveBeenCalled()
  })
})

describe('「Capa 요약」 글 표지 — 굵게 · 판정 글자', () => {
  const text = '26.12 Pre B/D 확보율 96%로 부족으로 봄 · 27.01 경고'
  const spans: SummarySpans = {
    items: [
      LINK,
      { start: 18, end: 21, kind: 'bold' },
      { start: 23, end: 25, kind: 'verdict', tone: 'shortage' },
      { start: 32, end: 37, kind: 'bold' },
      { start: 38, end: 40, kind: 'bold' },
    ],
  }

  it('달 · 퍼센트 · 「경고」 는 굵게, 링크 글 앞 달도 굵게 — 글은 그대로', () => {
    const { view } = screen(text, spans)
    const note = view.container.querySelector('.capa-summary-note') as HTMLElement
    expect([...note.querySelectorAll('strong')].map((node) => node.textContent)).toEqual(['26.12', '96%', '27.01', '경고'])
    expect(note.querySelector('.capa-summary-link strong')?.textContent).toBe('26.12')
    expect(shownText(note)).toBe(text.replace('부족으로', '■부족으로'))
  })

  it('「부족」 은 KPI 칸과 같은 판정 글자 — 색 없이도 「■ 부족」 글, 네모만 판정 색(낱말은 글 칸 글자 크기)', () => {
    const { view } = screen(text, spans)
    const verdict = view.container.querySelector('.capa-summary-note > .capa-metric-verdict') as HTMLElement
    expect(verdict.dataset.verdict).toBe('shortage')
    expect(verdict.textContent).toBe('■부족')
    expect(verdict.querySelector('.capa-metric-verdict-mark[aria-hidden=true]')?.textContent).toBe('■')
    expect(rule(CSS, '.capa-summary-note .capa-metric-verdict')['font-size']).toBe('inherit')
    expect(rule(CSS, '.capa-summary-note .capa-metric-verdict').color).toBeUndefined()
  })

  it('판정 글자는 글 줄 안 inline — 골라 복사한 글에 줄바꿈이 끼지 않고, 네모 뒤 틈은 여백 · 네모는 복사 글 밖(풍선 속은 공용 꼴 그대로)', () => {
    const look = rule(CSS, '.capa-summary-note > .capa-metric-verdict')
    expect(look.display).toBe('inline')
    expect(rule(CSS, '.capa-summary-note .capa-metric-verdict').display).toBeUndefined()
    const { view } = screen(text, spans)
    expect(view.container.querySelectorAll('.capa-summary-note > .capa-metric-verdict').length).toBe(1)
    const mark = rule(CSS, '.capa-summary-note > .capa-metric-verdict > .capa-metric-verdict-mark')
    expect(mark['margin-right']).toBe('0.25rem')
    expect(mark['user-select']).toBe('none')
  })
})
