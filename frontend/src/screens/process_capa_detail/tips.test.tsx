// Purpose: 시험 — 공정 상세 tertiary 단추 · 페이지 링크의 풍선(지금 st.button · st.page_link help=)은 공용 풍선이고 브라우저 title 이 없다. 꺼진 단추 · 링크는 감싼 칸이 Tab 을 받는다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PageLink, TertiaryButton } from './Controls.tsx'

afterEach(cleanup)

const tipOf = (wrap: Element | null) => wrap?.querySelector('.capa-tip')?.textContent

describe('공정 상세 단추 풍선', () => {
  it('꺼진 tertiary 단추 — 감싼 칸이 풍선 · Tab, 단추에 title 없음', () => {
    const view = render(<TertiaryButton label="이전 공정" srOnlyLabel dataKey="process_detail_previous_process" help="이쪽으로 넘길 미달 공정이 없습니다" disabled />)
    const button = view.container.querySelector('[data-key=process_detail_previous_process]') as HTMLButtonElement
    expect(button.getAttribute('title')).toBeNull()
    const wrap = button.closest('.pcd-tertiary-wrap')
    expect(wrap?.getAttribute('tabindex')).toBe('0')
    expect(tipOf(wrap)).toBe('이쪽으로 넘길 미달 공정이 없습니다')
  })

  it('풍선 없는 단추는 감싼 칸만(풍선 · Tab 없음)', () => {
    const view = render(<TertiaryButton label="다음 달" dataKey="process_detail_next_month" />)
    const wrap = view.container.querySelector('.pcd-tertiary-wrap')
    expect(wrap?.querySelector('.capa-tip')).toBeNull()
    expect(wrap?.getAttribute('tabindex')).toBeNull()
  })

  it('꺼진 페이지 링크 — 감싼 칸이 풍선 · Tab, 링크에 title 없음', () => {
    const view = render(<PageLink label="이 공정 제약 시뮬레이션" icon="call_split" href="/constraint_simulation" disabled help="설비 일정이 없어 열 수 없습니다" onGo={() => undefined} />)
    const link = view.container.querySelector('.pcd-page-link') as HTMLAnchorElement
    expect(link.getAttribute('title')).toBeNull()
    const wrap = link.closest('.pcd-page-link-wrap')
    expect(wrap?.getAttribute('tabindex')).toBe('0')
    expect(tipOf(wrap)).toBe('설비 일정이 없어 열 수 없습니다')
  })
})
