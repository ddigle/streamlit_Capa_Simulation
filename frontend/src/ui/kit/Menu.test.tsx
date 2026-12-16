// Purpose: 공용 메뉴(규격 K12) 시험 — 「<동사> ▾」 는 고르면 닫고 초점을 여는 단추로 돌린 뒤 그 일을 하며, 「내려받기 ▾」 는 받아도 열린 채다. ↑ ↓ · Home · End 로 줄을 옮긴다(옛 겉도 같은 키).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DownloadMenu, Menu, type MenuLook } from './Menu.tsx'

afterEach(cleanup)

const FILES = [
  { label: 'CSV', href: '#csv', file: 'demo.csv', name: 'demo_csv' },
  { label: '시트 엑셀', href: '#xlsx', file: 'demo.xlsx', name: 'demo_xlsx' },
  { label: '그림', href: '#png', file: 'demo.png', name: 'demo_png' },
]
const at = () => (document.activeElement as HTMLElement | null)?.dataset.key ?? ''

describe('공용 메뉴', () => {
  it('고르면 판이 닫히고 초점은 여는 단추에 — 그 일은 그 뒤에 한 번', () => {
    const picked = vi.fn<() => string | null | undefined>(() => document.activeElement?.getAttribute('aria-label'))
    const view = render(<Menu label="더 보기" icon="more_horiz" iconOnly items={[{ label: 'DEMO 등록', icon: 'library_add', name: 'demo', onPick: picked }]} />)
    const toggle = view.getByRole('button', { name: '더 보기' })
    expect(toggle.getAttribute('aria-haspopup')).toBe('menu')
    fireEvent.click(toggle)
    expect(view.getByRole('menu').getAttribute('aria-label')).toBe('더 보기')
    const item = view.getByRole('menuitem', { name: 'DEMO 등록' })
    act(() => item.focus())
    fireEvent.click(item)
    expect(picked.mock.results.map((result) => result.value)).toEqual(['더 보기'])
    expect(view.queryByRole('menu')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })

  it('「내려받기 ▾」 는 파일마다 고리 한 줄이고 받아도 열린 채다', () => {
    const view = render(<DownloadMenu label="내려받기" items={FILES} />)
    fireEvent.click(view.getByRole('button', { name: '내려받기' }))
    const items = view.getAllByRole('menuitem') as HTMLAnchorElement[]
    expect(items.map((item) => [item.tagName, item.getAttribute('href'), item.download])).toEqual(FILES.map((item) => ['A', item.href, item.file]))
    fireEvent.click(items[0] as HTMLElement)
    expect(view.queryByRole('menu')).not.toBeNull()
  })

  it.each(['kit', 'calc', 'gap', 'shk', 'pcd'] as MenuLook[])('↑ ↓ · Home · End 로 줄을 옮긴다 — 여는 단추에서 ↓ 는 첫 줄, 끝에서 돈다(%s 겉)', (look) => {
    const view = render(<DownloadMenu look={look} label="내려받기" items={FILES} />)
    const toggle = view.getByRole('button', { name: /내려받기/ })
    act(() => toggle.focus())
    // 닫힌 동안은 아무 일도 없다 — 화살표는 페이지 굴림 몫이다.
    expect(fireEvent.keyDown(toggle, { key: 'ArrowDown' })).toBe(true)
    fireEvent.click(toggle)
    const press = (key: string) => {
      const kept = fireEvent.keyDown(document.activeElement as Element, { key })
      return [kept, at()]
    }
    expect(press('ArrowDown')).toEqual([false, 'demo_csv'])
    expect(press('ArrowDown')).toEqual([false, 'demo_xlsx'])
    expect(press('End')).toEqual([false, 'demo_png'])
    expect(press('ArrowDown')).toEqual([false, 'demo_csv'])
    expect(press('ArrowUp')).toEqual([false, 'demo_png'])
    expect(press('Home')).toEqual([false, 'demo_csv'])
    // 덧쇠 조합은 앱 · 브라우저 몫이라 받지 않는다.
    expect(fireEvent.keyDown(document.activeElement as Element, { key: 'ArrowDown', altKey: true })).toBe(true)
  })
})
