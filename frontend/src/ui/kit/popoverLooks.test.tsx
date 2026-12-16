// Purpose: 팝오버 · 「내려받기 ▾」 감싸개가 공용 팝오버(옛 겉 look)로 그려도 짜임 · 클래스 · 이름 · 풍선 이음이 옮기기 전 그대로인지 — 겉마다 닫힘 · 열림 · 풍선 뜸을 그려 낸 글을 표(옮기기 전 코드로 뜬 것)와 견준다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { createElement, type ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Popover as Admin } from '../../screens/admin_area/parts.tsx'
import { DownloadMenu as GapDownloads } from '../../screens/available_equipment_status/Gap.tsx'
import { Popover as Loader } from '../../screens/available_equipment_status/Loader.tsx'
import { DownloadMenu as CalcDownloads } from '../../screens/calculation_result/controls.tsx'
import { DownloadMenu as DetailDownloads } from '../../screens/process_capa_detail/Controls.tsx'
import { Downloads } from '../../screens/required_shortening/dialogs.tsx'
import { Popover as Shortening } from '../../screens/required_shortening/parts.tsx'
import { StPopover } from '../../screens/space_status/widgets.tsx'
import { Popover as Stlike } from '../stlike/stlike.tsx'
import { TIP_DELAY_FALLBACK_MS } from '../Tip.tsx'
import { Menu } from './Menu.tsx'
import { POPOVER_LOOKS } from './Popover.tsx'
import { POPOVER_TABLE } from './popoverLooks.table.ts'

afterEach(() => {
  vi.useRealTimers()
  cleanup()
})

const body = <input aria-label="DEMO 칸" />
const press = () => undefined
const FILES = [
  { label: 'CSV', href: '/demo.csv', file: 'demo.csv' },
  { label: '시트 엑셀', href: '/demo.xlsx', file: 'demo.xlsx' },
]
const CASES: Record<string, ReactElement> = {
  'stl 보통': <Stlike label="DEMO 판" icon="edit" name="demo">{body}</Stlike>,
  'stl 풍선 · 그림 없음': <Stlike label="DEMO 판" help="누르면 무엇이 되는지">{body}</Stlike>,
  'stl 잠김': <Stlike label="DEMO 판" icon={null} disabled name="demo">{(close) => <button type="button" onClick={close}>닫기</button>}</Stlike>,
  'adm 보통': <Admin label="DEMO 판" name="demo">{body}</Admin>,
  'adm 풍선 · 넓은 판': <Admin label="DEMO 판" icon="list" name="demo" wide help="DEMO 풍선">{body}</Admin>,
  'shk 보통': <Shortening label="DEMO 판" icon="bookmark_add" name="demo">{() => body}</Shortening>,
  'shk 풍선 · 넓은 단추': <Shortening label="DEMO-P01 외 1개" name="demo" wide title="DEMO-P01 · DEMO-P02">{() => body}</Shortening>,
  'space 보통': <StPopover label="DEMO 판" icon="swap_horiz" testId="demo">{body}</StPopover>,
  'space 풍선 · 넓힘 · 판 폭': <StPopover label="DEMO 판" stretch width={320} help="**DEMO** 풍선">{body}</StPopover>,
  'space 잠김': <StPopover label="DEMO 판" disabled>{body}</StPopover>,
  'space 바깥이 엶': <StPopover label="DEMO 판" open onOpenChange={press}>{body}</StPopover>,
  'pcd 보통': <DetailDownloads label="내려받기" dataKey="demo" items={FILES.map((item) => ({ ...item, name: item.file.replace('.', '_') }))} />,
  'calc 보통': <CalcDownloads label="내려받기" name="demo" items={FILES} />,
  'gap 보통': <GapDownloads label="내려받기" name="demo" items={FILES} />,
  'shkdown 보통': <Downloads label="내려받기" items={FILES.map((item) => ({ key: item.file, label: item.label, fileName: item.file, href: item.href }))} />,
  'plan 풍선 · 그림만': (
    <Menu look="plan" label="더 보기" icon="more_horiz" iconOnly help="더 보기" name="pkg_plan_more" items={[{ label: '가상 제품 등록', icon: 'library_add', name: 'open_virtual_product', onPick: press }]} />
  ),
  'eql 닫힘': <Loader label="공정별" fullName="공정으로 불러오기" title="공정으로 불러오기" open={false} testId="demo" onToggle={press}>{body}</Loader>,
  'eql 열림 · 넓은 판': <Loader label="조건별" fullName="조건으로 불러오기" title="DEMO 조건" open wide testId="demo" onToggle={press}>{body}</Loader>,
}

const same = (html: string) => html.replace(/(\s)(id|aria-describedby|aria-controls)="[^"]*"/g, '$1$2="ID"')

/** 닫힘 → 마우스 올림(풍선) → 열림 — 세 장면의 그려 낸 글. */
function scenes(item: ReactElement): string[] {
  vi.useFakeTimers()
  const view = render(createElement('div', null, item))
  const root = view.container.firstElementChild as HTMLElement
  const button = root.querySelector('button') as HTMLButtonElement
  const out = [same(root.innerHTML)]
  fireEvent.pointerEnter(button, { pointerType: 'mouse' })
  act(() => vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS))
  out.push(same(root.innerHTML))
  fireEvent.pointerLeave(button, { pointerType: 'mouse' })
  act(() => vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS))
  fireEvent.click(button)
  out.push(same(root.innerHTML))
  view.unmount()
  return out
}

/** 속성 차례를 보지 않는 견줌. */
const canon = (html: string) => html.replace(/<([a-z0-9]+)((?:\s[^<>]*?)?)>/g, (_whole, tag: string, attrs: string) => `<${tag} ${(attrs.match(/[\w-]+(?:="[^"]*")?/g) ?? []).sort().join(' ')}>`)

describe('화면 팝오버 부품의 옛 겉', () => {
  it('표는 장면마다 한 줄이다', () => {
    expect(Object.keys(POPOVER_TABLE)).toEqual(Object.keys(CASES))
  })

  it('옛 겉마다 장면이 있다(장면 이름의 첫 낱말이 겉)', () => {
    const drawn = new Set(Object.keys(CASES).map((name) => name.split(' ')[0]))
    expect(POPOVER_LOOKS.filter((look) => look !== 'kit' && !drawn.has(look))).toEqual([])
  })

  it.each(Object.keys(CASES))('%s', (name) => {
    const [shut, over, opened] = POPOVER_TABLE[name] ?? ['', null, null]
    const now = scenes(CASES[name] as ReactElement).map(canon)
    expect(now).toEqual([shut, over ?? shut, opened ?? over ?? shut].map(canon))
  })
})
