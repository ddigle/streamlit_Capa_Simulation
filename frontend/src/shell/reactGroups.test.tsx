// Purpose: 시험 — 새 화면 전용 상자(react_groups)가 선언 자리(after) 바로 뒤에 「현황 요약」 줄 없이 서고, 공통 줄이 없는 화면에서도 화면 칸 자리가 서며, 상자 칸이 없는 옛 목록은 그대로 서는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Manifest } from '../api/types.ts'
import { PageConditionRow, Sidebar } from './Sidebar.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repo = here.slice(0, here.lastIndexOf('/frontend/src/'))

type GenManifest = Omit<Manifest, 'support' | 'hide_unfinished' | 'admin_locked'> & {
  support: { label: string; icon: string; admin_area: string; pages: string[] }
}

/** 생성물 껍데기 목록을 창구 꼴로(서버 shell_manifest.manifest — 판정 칸 gate 는 걷는다). */
function manifest(): Manifest {
  const gen = JSON.parse(fs.readFileSync(`${repo}/src/capa_simulation/api/gen/shell_manifest.json`, 'utf8')) as GenManifest
  return {
    ...gen,
    react_groups: (gen.react_groups ?? []).map(({ slug, title, icon, after, pages }) => ({ slug, title, icon, after, pages })),
    support: { label: gen.support.label, icon: gen.support.icon, pages: [gen.support.admin_area, ...gen.support.pages] },
    hide_unfinished: false,
    admin_locked: false,
  }
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(
      async () => new Response(JSON.stringify({ data: null, error: 'not_found', message: '' }), { status: 404, headers: { 'X-Capa-Api': '1' } }),
    ),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount(listed: Manifest, extra: { active?: string; showConditions?: boolean; pageConditions?: boolean } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const noop = () => undefined
  const onGo = vi.fn<(key: string) => void>()
  const view = render(
    <QueryClientProvider client={client}>
      <Sidebar
        manifest={listed}
        active={extra.active ?? 'home'}
        conditions={undefined}
        showConditions={extra.showConditions ?? false}
        pageConditions={extra.pageConditions ?? false}
        credits={undefined}
        onGo={onGo}
        setCardSlot={noop}
        onCollapse={noop}
      />
    </QueryClientProvider>,
  )
  return { ...view, onGo }
}

/** 사이드바 상자 차례(data-key 가 `_box` 로 끝나는 것). */
function boxes(container: HTMLElement): string[] {
  return [...container.querySelectorAll<HTMLElement>('section[data-key$="_box"]')].map((box) => box.dataset.key ?? '')
}

describe('새 화면 전용 상자', () => {
  it('선언 자리(after) 상자 바로 뒤에 서고 「현황 요약」 줄 없이 세 화면만 든다', () => {
    const listed = manifest()
    const { container, onGo } = mount(listed)
    const order = boxes(container)
    const at = order.indexOf('production_support_box')
    expect(at).toBe(order.indexOf('production_progress_box') + 1)
    const box = container.querySelector<HTMLElement>('[data-key="production_support_box"]')!
    expect(box.querySelector('.capa-nav-box-body')).toBeNull()
    fireEvent.click(box.querySelector('button.capa-nav-box-head')!)
    const links = [...box.querySelectorAll<HTMLAnchorElement>('a[data-nav]')]
    expect(links.map((link) => link.dataset.nav)).toEqual(['improve_map', 'improve_cards', 'improve_report'])
    expect(box.textContent).not.toContain(listed.group_main_label)
    fireEvent.click(links[0]!)
    expect(onGo).toHaveBeenCalledWith('improve_map')
  })

  it('지금 화면이 든 상자는 펴서 연다', () => {
    const { container } = mount(manifest(), { active: 'improve_cards' })
    const box = container.querySelector<HTMLElement>('[data-key="production_support_box"]')!
    expect(box.dataset.open).toBe('true')
    expect(box.querySelector('a[aria-current="page"]')?.getAttribute('data-nav')).toBe('improve_cards')
  })

  it('after 가 null 이면 HOME 링크 바로 뒤 · 그리는 상자에 없는 자리면 상자들 끝에 선다', () => {
    const listed = manifest()
    const group = listed.react_groups![0]!
    const first = mount({ ...listed, react_groups: [{ ...group, after: null }] })
    expect(boxes(first.container)[0]).toBe('production_support_box')
    first.unmount()
    const loose = mount({ ...listed, react_groups: [{ ...group, after: 'no_such_group' }] })
    const order = boxes(loose.container).filter((key) => listed.groups.some((item) => `${item.slug}_box` === key) || key === 'production_support_box')
    expect(order.at(-1)).toBe('production_support_box')
  })

  it('상자 칸이 없는 옛 목록은 지금 상자만 그대로 선다', () => {
    const { react_groups: _dropped, ...old } = manifest()
    const now = boxes(mount(old).container)
    cleanup()
    const withBox = boxes(mount(manifest()).container)
    expect(now).toEqual(withBox.filter((key) => key !== 'production_support_box'))
  })
})

describe('화면 칸 조건 자리', () => {
  it('공통 줄이 0 인 화면에서도 화면 칸 자리가 선다(조건 구역 제목과 함께)', () => {
    const { container } = mount(manifest(), { active: 'improve_map', showConditions: true, pageConditions: true })
    expect(container.querySelector('.capa-conditions .capa-page-conditions')).not.toBeNull()
    expect(container.querySelectorAll('.capa-conditions .capa-condition')).toHaveLength(0)
  })

  it('화면 칸 인자가 없으면 공통 줄 0 인 조건 판은 지금처럼 서지 않는다', () => {
    const { container } = mount(manifest(), { showConditions: true })
    expect(container.querySelector('.capa-page-conditions')).toBeNull()
  })

  it('화면 칸 한 줄 — 이름 줄 + 값 단추, 잠기면 까닭 풍선 칸이 초점을 받는다', () => {
    const onOpen = vi.fn<() => void>()
    const open = render(<PageConditionRow slug="demo" name="DEMO 칸" value="전체" icon="category" help="DEMO 도움말" onOpen={onOpen} />)
    const row = open.container.querySelector<HTMLElement>('.capa-condition[data-slug="page_demo"]')!
    expect(row.querySelector('.capa-condition-name')?.textContent).toBe('DEMO 칸')
    const field = row.querySelector<HTMLButtonElement>('[data-key="sidebar_page_demo_field"]')!
    expect(field.disabled).toBe(false)
    expect(row.querySelector('.capa-condition-tip')?.hasAttribute('tabindex')).toBe(false)
    fireEvent.click(field)
    expect(onOpen).toHaveBeenCalledTimes(1)
    open.unmount()
    const locked = render(<PageConditionRow slug="demo" name="DEMO 칸" value="전체" disabled why="DEMO 까닭" help="DEMO 도움말" onOpen={onOpen} />)
    const wrap = locked.container.querySelector<HTMLElement>('.capa-condition-tip')!
    expect(wrap.getAttribute('tabindex')).toBe('0')
    expect(locked.container.querySelector<HTMLButtonElement>('[data-key="sidebar_page_demo_field"]')!.disabled).toBe(true)
    fireEvent.focus(wrap)
    fireEvent.mouseEnter(wrap)
    expect(locked.container.textContent).toContain('DEMO 까닭')
    expect(locked.container.textContent).not.toContain('DEMO 도움말')
  })

  it('값 칸(field)을 주면 이름 줄 없이 그 칸만 선다', () => {
    const { container } = render(<PageConditionRow slug="demo_range" name="기간" field={<span data-testid="demo-field">DEMO</span>} />)
    const row = container.querySelector<HTMLElement>('[data-slug="page_demo_range"]')!
    expect(row.querySelector('.capa-condition-name')).toBeNull()
    expect(row.querySelector('[data-testid="demo-field"]')).not.toBeNull()
  })
})
