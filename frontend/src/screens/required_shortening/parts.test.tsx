// Purpose: 시험 — 필요 단축 일정 부품.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { askParams, FIRST_ASK, readHighlight, type CardView, type Strip } from './api.ts'
import { ValueBand } from '../../ui/ValueBand.tsx'
import { CumulativeStrip, Help, linkHref, Popover, ProcessCard } from './parts.tsx'

afterEach(cleanup)

const CARD: CardView = {
  process: 'Pre B/D',
  name: 'Pre B/D',
  original: null,
  cutoff: 'Cut-off 5일',
  badge: { status: 'shortage', text: '최대 부족 4.24대 · 단축 5대 · 신규 0대' },
  highlight: null,
  months: ['26.11', '26.12'],
  rows: [
    { label: '가용대수', cells: [{ num: '34.00', subs: [''] }, { num: '32.39', subs: ['→ 36.65'] }] },
    { label: '확보율', cells: [{ chip: { text: '97%', status: 'shortage' } }, { chip: null }] },
    {
      label: '과부족 (목표 110%)',
      cells: [{ num: '+0.25' }, { num: '−4.24', short: true, subs: ['→ +0.03', '기한 지남'], title: '단축으로 못 채움(기한 지남)' }],
    },
  ],
  units: {
    axis: [{ text: '26.11', left: 0 }, { text: '26.12', left: 50 }],
    lines: [50],
    today: 3.3,
    rows: [
      {
        name: 'DEMO-PBD-035',
        title: 'DEMO-PBD-035 · 현재 Qual 2026-12-26 → 목표 Qual 2026-11-25 · −31일',
        kind: 'cut',
        result: '−31일',
        dates: [
          ['현재', '12.26'],
          ['단축', '11.25'],
        ],
        marks: { target: 40, current: 90, width: 50, other: 70 },
      },
      { name: '추가1', title: '추가1 · 신규 필요 Qual 2026-12-10', kind: 'new', result: '신규', dates: [['필요', '12.10']], marks: { need: 65 } },
    ],
    empty: null,
  },
  links: { detail: { process: 'Pre B/D', from: 'shortening' }, space: { layer: 'short', proc: 'Pre B/D', target: '1.1' } },
}

describe('필요 단축 일정 부품', () => {
  it('요약 넷은 값 띠 칸 — 라벨 · 값만 그린다(회색 줄 · 판정 없음)', () => {
    render(<ValueBand label="필요 단축 일정 요약" dataKey="shk-band" items={[{ label: '부족 공정', value: '6 / 12' }, { label: '최대 단축', value: '194일' }]} />)
    expect(screen.getByLabelText('필요 단축 일정 요약').textContent).toBe('부족 공정6 / 12최대 단축194일')
  })

  it('공정 카드는 서버 글 · 상태 이름 · 자리 백분율을 그대로 그린다', () => {
    const onLink = vi.fn<(path: string, params: Record<string, string>) => void>()
    const view = render(<ProcessCard card={CARD} onLink={onLink} />)
    const card = view.getByLabelText('Pre B/D')
    expect(card.querySelector('.shk-badge')?.getAttribute('data-status')).toBe('shortage')
    expect(card.querySelector('.shk-short')?.textContent).toBe('−4.24')
    expect(card.querySelector('[title="단축으로 못 채움(기한 지남)"]')?.textContent).toContain('기한 지남')
    const unit = card.querySelector('[data-kind=cut]') as HTMLElement
    expect(unit.title).toContain('목표 Qual 2026-11-25')
    expect(unit.querySelector('.shk-unit-dates')?.textContent).toBe('현재 12.26 → 단축 11.25')
    expect((unit.querySelector('.shk-mark-line') as HTMLElement).style.width).toBe('50%')
    expect((unit.querySelector('.shk-other') as HTMLElement).style.left).toBe('70%')
    expect(card.querySelector('[data-kind=new] .shk-new')?.textContent).toBe('신규')
    expect(card.querySelector('.shk-today')).toBeTruthy()
    fireEvent.click(view.getByText('도면에서 보기'))
    expect(onLink).toHaveBeenCalledWith('/space_status', { layer: 'short', proc: 'Pre B/D', target: '1.1' })
    expect(view.getByText('공정 Capa 상세에서 근거 보기').closest('a')?.getAttribute('href')).toBe(
      linkHref('/process_capa_detail', { process: 'Pre B/D', from: 'shortening' }),
    )
  })

  it('누적 진척 띠 — 기록 없음 · 목표 미지정 표지와 꺼진 「주차별」', () => {
    const strip: Strip = {
      label: '누적 진척',
      spark: null,
      latest: null,
      change: null,
      goal: null,
      weeksDisabled: true,
      weeksHelp: '기록이 없습니다 — 「누적 진척 설정」 에서 적습니다.',
    }
    render(<CumulativeStrip strip={strip} open={false} onToggle={() => undefined} />)
    expect(screen.getByText('기록 없음')).toBeTruthy()
    expect(screen.getByText('최종 목표 미지정')).toBeTruthy()
    expect((screen.getByText('주차별').closest('button') as HTMLButtonElement).disabled).toBe(true)
  })

  it('누적 진척 띠 — 꺾은선 · 지난 기록 대비 · 목표 길', () => {
    const strip: Strip = {
      label: '누적 진척',
      spark: { points: [[0, 0], [1, 0.1]], goal: 0.85, alt: '주차별 기록 2개' },
      latest: { days: '623일', week: '26-W45' },
      change: { text: '지난 기록 대비 ▼ −40일', tone: 'down' },
      goal: { target: '최종 목표 100일(26-W52)', route: { from: '첫 기록 663일(26-W43) →', share: 7.1, left: { text: '남은 523일', note: null, tone: 'plain' } } },
      weeksDisabled: false,
      weeksHelp: null,
    }
    const view = render(<CumulativeStrip strip={strip} open={false} onToggle={() => undefined} />)
    expect(view.getByRole('img', { name: '주차별 기록 2개' })).toBeTruthy()
    expect(view.container.querySelector('.shk-cum-change')?.getAttribute('data-tone')).toBe('down')
    expect((view.container.querySelector('.shk-cum-fill') as HTMLElement).style.width).toBe('7.1%')
  })

  it('라벨 안 ⓘ 는 단추가 아닌 칸이라 라벨이 그 뒤 고르기를 가리키고, 풍선은 공용 부품(지금 help= 처럼 마크다운 — 굵게 · 막은 이름 · 초점을 받음)', () => {
    vi.useFakeTimers()
    try {
      render(
        <label>
          <span>
            카드 차례 <Help text={'**강조** 공정은 늘 맨 위 · DA\\*31\\*R'} />
          </span>
          <select>
            <option>표시순서</option>
          </select>
        </label>,
      )
      expect(screen.getByLabelText(/카드 차례/).tagName).toBe('SELECT')
      const mark = document.querySelector('.shk-help') as HTMLElement
      expect(mark.tagName).toBe('SPAN')
      expect(mark.tabIndex).toBe(0)
      expect(mark.hasAttribute('title')).toBe(false)
      expect(mark.hasAttribute('aria-describedby')).toBe(false)
      fireEvent.focus(mark)
      act(() => vi.advanceTimersByTime(1000))
      const tip = document.getElementById(mark.getAttribute('aria-describedby') ?? '')
      expect(tip?.className).toBe('capa-tip')
      expect(tip?.querySelector('strong')?.textContent).toBe('강조')
      expect(tip?.textContent).toBe('강조 공정은 늘 맨 위 · DA*31*R')
    } finally {
      vi.useRealTimers()
    }
  })

  it('라벨 안 ⓘ 를 누르면 곧바로 열려 고정되고(라벨이 칸으로 초점을 옮기지 않음) 마우스가 떠나도 남으며, Enter · Space · Esc · 다시 누름에 닫힌다', () => {
    vi.useFakeTimers()
    try {
      render(
        <div>
          <label>
            <span>
              진척 비교 <Help text="**기준선** 을 고르면 비교합니다" />
            </span>
            <select>
              <option>비교 안 함</option>
            </select>
          </label>
          <button type="button">바깥</button>
        </div>,
      )
      const mark = document.querySelector('.shk-help') as HTMLElement
      const shown = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)
      fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
      fireEvent.pointerDown(mark, { pointerType: 'mouse' })
      act(() => mark.focus())
      // 누름은 라벨에 넘기지 않는다(넘기면 고르기 칸으로 초점이 가 풍선이 닫힌다).
      expect(fireEvent.click(mark)).toBe(false)
      expect(shown().map((node) => node.textContent)).toEqual(['기준선 을 고르면 비교합니다'])
      fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
      act(() => vi.advanceTimersByTime(3000))
      expect(shown()).toHaveLength(1)
      fireEvent.click(mark)
      expect(shown()).toHaveLength(0)
      // 키보드 — Enter · Space 로 고정 · 닫음, Esc 로 닫음(초점은 ⓘ 에).
      fireEvent.keyDown(mark, { key: 'Enter' })
      expect(shown()).toHaveLength(1)
      fireEvent.keyDown(mark, { key: ' ' })
      expect(shown()).toHaveLength(0)
      fireEvent.keyDown(mark, { key: ' ' })
      expect(shown()).toHaveLength(1)
      fireEvent.keyDown(mark, { key: 'Escape' })
      expect(shown()).toHaveLength(0)
      expect(document.activeElement).toBe(mark)
      // 바깥 누름에 닫힘.
      fireEvent.click(mark)
      fireEvent.pointerDown(screen.getByRole('button', { name: '바깥' }), { pointerType: 'mouse' })
      expect(shown()).toHaveLength(0)
    } finally {
      vi.useRealTimers()
    }
  })

  it('팝오버는 누르면 펴지고 Esc 로 닫힌다', () => {
    render(
      <Popover label="내려받기" name="dl">
        {() => <a href="/x">파일</a>}
      </Popover>,
    )
    fireEvent.click(screen.getByText('내려받기'))
    expect(screen.getByText('파일')).toBeTruthy()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByText('파일')).toBeNull()
  })

  it('질의는 빈 화면 값을 싣지 않는다(서버가 첫 화면 값으로 심는다)', () => {
    const empty = askParams({ revision: null, period: null }, FIRST_ASK)
    expect(empty.toString()).toBe('')
    const asked = askParams(
      { revision: 'r1', period: [202601, 202812] },
      { ...FIRST_ASK, level: 1.15, basis: '설비 마스터', processes: ['A'] },
      { upeh: { percent: 110, start: 202701, end: 202703 }, highlight: { process: 'P', source: 'board' } },
    )
    expect(Object.fromEntries(asked)).toEqual({
      source: 'revision:r1',
      from: '202601',
      to: '202812',
      level: '115',
      basis: '설비 마스터',
      processes: '["A"]',
      upeh: '110',
      upeh_from: '202701',
      upeh_to: '202703',
      highlight: 'P',
      highlight_from: 'board',
    })
  })

  it('UPEH 범위 밖 값은 가까운 끝, 공정 Capa 상세가 적은 글 강조는 「공정 Capa 상세에서」 로 읽는다', () => {
    const asked = askParams({ revision: null, period: null }, FIRST_ASK, { upeh: { percent: 300, start: null, end: null }, highlight: readHighlight('Q') })
    expect(Object.fromEntries(asked)).toEqual({ upeh: '150', highlight: 'Q' })
    expect(readHighlight(null)).toBeNull()
    expect(readHighlight({ process: 'Q', source: 'nowhere' })).toBeNull()
  })
})
