// Purpose: 화면의 작은 부품(배지 · 칩 · 토글)이 공용 부품(옛 겉 look)으로 그려도 짜임 · 클래스 · 표지가 옮기기 전 그대로인지 — 옛 겉 모두를 상태별로 그려 낸 글을 표(옮기기 전 코드로 뜬 것)와 견준다.
import { cleanup, render } from '@testing-library/react'
import { createElement, type ReactElement } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Toggle as CalcToggle } from '../../screens/calculation_result/controls.tsx'
import { Toggle as ConstraintToggle } from '../../screens/constraint_simulation/widgets.tsx'
import { Badge as DetailBadge, Toggle as DetailToggle } from '../../screens/process_capa_detail/Controls.tsx'
import { StToggle } from '../../screens/space_status/widgets.tsx'
import { Toggle as TargetToggle } from '../../screens/standard_target_capa/widgets.tsx'
import { Badge as WidgetBadge, Toggle as WidgetToggle } from '../controls.tsx'
import { Badge as LikeBadge } from '../stlike/stlike.tsx'
import { Badge, BADGE_LOOKS } from './Badge.tsx'
import { Chip, CHIP_LOOKS } from './Chip.tsx'
import { Toggle, TOGGLE_LOOKS } from './Toggle.tsx'
import { WIDGET_LOOKS } from './widgetLooks.table.ts'

afterEach(cleanup)

const press = () => undefined

/** 갈래마다 — 옛 겉 이름 목록과, 장면 이름(첫 낱말이 겉) → 그림. 화면의 감싸개가 있으면 감싸개로, 화면이 바로 부르면 공용 부품으로 그린다. */
const PARTS: Record<string, { looks: readonly string[]; cases: Record<string, ReactElement> }> = {
  badge: {
    looks: BADGE_LOOKS,
    cases: {
      'st 보통': <WidgetBadge color="green">처리</WidgetBadge>,
      'stl 그림': (
        <LikeBadge color="orange" icon="edit_note">
          적용 전
        </LikeBadge>
      ),
      'stl 브라우저 풍선': (
        <Badge look="stl" mark="green" title="곁글">
          새로
        </Badge>
      ),
      'pcd 아는 색': <DetailBadge color="red" text="투자 검토 대상" />,
      'pcd 모르는 색': <DetailBadge color="teal" text="투자 검토 대상" />,
      'stc 보통': (
        <Badge look="stc" mark="blue">
          공용
        </Badge>
      ),
      'capa 보통': (
        <Badge look="capa" mark="red">
          부족
        </Badge>
      ),
      'cs 보통': (
        <Badge look="cs" mark="red">
          부족
        </Badge>
      ),
      'hs 그림': (
        <Badge look="hs" icon="visibility_off">
          숨김
        </Badge>
      ),
      'shk 보통': (
        <Badge look="shk" mark="highlight">
          강조
        </Badge>
      ),
      'prog 표지': (
        <Badge look="prog" mark="muted" name="demo">
          이름 바뀜
        </Badge>
      ),
    },
  },
  chip: {
    looks: CHIP_LOOKS,
    cases: {
      'st 빼기': <Chip look="st" text="A" onRemove={press} />,
      'calc 보통': <Chip look="calc" text="A" />,
      'eq 보통': <Chip look="eq" text="A" />,
      'pcd 빼기': <Chip look="pcd" text="A" onRemove={press} />,
      'cs 빼기 잠김': <Chip look="cs" text="A" disabled onRemove={press} />,
      'hs 없는 값 빼기': <Chip look="hs" text="A" mark onRemove={press} />,
      'shk 판정': <Chip look="shk" mark="secure" text="101.2%" />,
      'smg 판정': <Chip look="smg" mark="ok" text="계산됨" />,
      'band 보통': <Chip look="band" text="A" />,
      'map3d 보통': <Chip look="map3d" text="가용" />,
      'map3d 테': <Chip look="map3d" mark="late" lead={<span className="capa-space3d-ring" data-ring="late" aria-hidden="true" />} text="지연" />,
    },
  },
  toggle: {
    looks: TOGGLE_LOOKS,
    cases: {
      'st 켬': <WidgetToggle label="미해결만" checked onChange={press} dataKey="demo" />,
      'st 이름 숨김': <WidgetToggle label="미해결만" hideLabel checked={false} onChange={press} />,
      'calc 켬': <CalcToggle label="GAP" value onChange={press} name="demo" />,
      'calc 끔': <CalcToggle label="GAP" value={false} onChange={press} name="demo" />,
      'pcd 켬 · 풍선': <DetailToggle label="한눈에" on help="풍선 글" dataKey="demo" onChange={press} />,
      'pcd 잠김': <DetailToggle label="한눈에" on={false} disabled dataKey="demo" onChange={press} />,
      'cs 켬 · 풍선': <ConstraintToggle name="demo" label="보유만" help="풍선 글" value onChange={press} />,
      'cs 잠김': <ConstraintToggle name="demo" label="보유만" value={false} disabled onChange={press} />,
      'home 켬': <Toggle look="home" label="비교" checked onChange={press} name="demo" />,
      'home 잠김 · 풍선': <Toggle look="home" label="비교" checked={false} disabled help="풍선 글" onChange={press} name="demo" />,
      'lc 켬': <Toggle look="lc" label="상세" checked onChange={press} name="demo" />,
      'stc 켬': <TargetToggle label="PKG" checked onChange={press} testId="demo-id" />,
      'space 켬 · 풍선': <StToggle label="반입 일정" checked onChange={press} help="풍선 글" testId="demo-id" />,
      'space 켠 채 잠김': <StToggle label="반입 일정" checked disabled onChange={press} help="까닭" testId="demo-id" />,
    },
  },
}

/** 그려 낸 글 — React 가 매긴 id 와 라디오 묶음 이름만 같은 이름으로. */
function markup(item: ReactElement): string {
  const view = render(createElement('div', null, item))
  const html = (view.container.firstElementChild as HTMLElement).innerHTML
  view.unmount()
  return html
    .replace(/(\s)(id|aria-describedby|aria-controls|aria-labelledby|for)="[^"]*"/g, '$1$2="ID"')
    .replace(/(<input[^>]*type="radio"[^>]*?) name="[^"]*"/g, '$1 name="ID"')
}

/** 속성 차례를 보지 않는 견줌. */
const canon = (html: string) => html.replace(/<([a-z0-9]+)((?:\s[^<>]*?)?)>/g, (_whole, tag: string, attrs: string) => `<${tag} ${(attrs.match(/[\w-]+(?:="[^"]*")?/g) ?? []).sort().join(' ')}>`)

describe.each(Object.entries(PARTS))('작은 부품의 옛 겉 — %s', (part, { looks, cases }) => {
  const table = WIDGET_LOOKS[part] ?? {}
  it('표는 장면마다 한 줄이고, 옛 겉마다 장면이 있다', () => {
    expect(Object.keys(table)).toEqual(Object.keys(cases))
    expect([...new Set(Object.keys(cases).map((name) => name.split(' ')[0]))].sort()).toEqual([...looks].sort())
  })
  it.each(Object.keys(cases))('%s', (name) => {
    expect(canon(markup(cases[name] as ReactElement))).toBe(canon(table[name] ?? ''))
  })
})

it('견줄 갈래가 표와 같다', () => {
  expect(Object.keys(WIDGET_LOOKS)).toEqual(Object.keys(PARTS))
})
