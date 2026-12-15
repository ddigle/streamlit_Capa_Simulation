// Purpose: 화면의 작은 부품(배지 · 칩 · 토글 · 펼침 · 고르기 묶음 · 라디오 · 칩 고르기 · 탭 줄)이 공용 부품(옛 겉 look)으로 그려도 짜임 · 클래스 · 표지가 옮기기 전 그대로인지 — 옛 겉 모두를 상태별로 그려 낸 글을 표(옮기기 전 코드로 뜬 것)와 견준다.
import { cleanup, render } from '@testing-library/react'
import { createElement, type ReactElement } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Expander as AdminExpander } from '../../screens/admin_area/parts.tsx'
import { ScreenTabs, Segmented as EquipmentSegmented } from '../../screens/available_equipment_status/controls.tsx'
import { Expander as CalcExpander, InnerTabs, Segmented as CalcSegmented, Toggle as CalcToggle } from '../../screens/calculation_result/controls.tsx'
import { Segmented as ConstraintSegmented, Toggle as ConstraintToggle } from '../../screens/constraint_simulation/widgets.tsx'
import { ViewSwitch } from '../../screens/home/HomeBoard.tsx'
import { Expander as HomeExpander } from '../../screens/home/index.tsx'
import { LobChartSwitch, type LobChartBlock } from '../../screens/home/LobChartSwitch.tsx'
import type { TableViewsBlock } from '../../screens/home/types.ts'
import { Badge as DetailBadge, Expander as DetailExpander, Pills as DetailPills, Segmented as DetailSegmented, Toggle as DetailToggle } from '../../screens/process_capa_detail/Controls.tsx'
import { Expander as ShorteningExpander } from '../../screens/required_shortening/parts.tsx'
import { StPills, StSegmented } from '../../screens/space_status/LayerParts.tsx'
import { StExpander, StRadio, StToggle } from '../../screens/space_status/widgets.tsx'
import { Expander as TargetExpander, Segmented as TargetSegmented, Toggle as TargetToggle } from '../../screens/standard_target_capa/widgets.tsx'
import { homeStore } from '../../state/home.ts'
import { Badge as WidgetBadge, Expander as WidgetExpander, Toggle as WidgetToggle } from '../controls.tsx'
import { Badge as LikeBadge, Expander as LikeExpander, Radio as LikeRadio, Segmented as LikeSegmented, Tabs as LikeTabs } from '../stlike/stlike.tsx'
import { Badge, BADGE_LOOKS } from './Badge.tsx'
import { Chip, CHIP_LOOKS } from './Chip.tsx'
import { Expander, EXPANDER_LOOKS } from './Expander.tsx'
import { Pills, PILLS_LOOKS } from './Pills.tsx'
import { Radio, RADIO_LOOKS } from './Radio.tsx'
import { Segmented, SEGMENTED_LOOKS } from './Segmented.tsx'
import { Tabs, TABS_LOOKS } from './Tabs.tsx'
import { Toggle, TOGGLE_LOOKS } from './Toggle.tsx'
import { WIDGET_LOOKS } from './widgetLooks.table.ts'

afterEach(cleanup)

const press = () => undefined
const body = <p>본문</p>
const AB = ['A', 'B']
const OPTIONS = AB.map((value) => ({ value, label: value }))
const LETTERS: [string, string][] = [
  ['a', 'A'],
  ['b', 'B'],
]
const TEXTS = LETTERS.map(([value, text]) => ({ value, text }))
const views = (locked: boolean): TableViewsBlock => ({
  options: [
    { value: 'value', label: '값' },
    { value: 'diff', label: '차이' },
  ],
  lob: 'value',
  plan: 'value',
  locked,
  help: locked ? '비교 시나리오가 없습니다' : null,
  stopped: false,
})
const lob = (locked: boolean): LobChartBlock => ({
  options: [
    { value: 'secure', label: '확보 현황' },
    { value: 'gap', label: '과부족' },
  ] as unknown as LobChartBlock['options'],
  value: 'secure' as LobChartBlock['value'],
  locked,
})
const box = { x: 0, y: 0, w: 10, h: 10 }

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
  expander: {
    looks: EXPANDER_LOOKS,
    cases: {
      'st 접힘 · 그림 · 낡음': (
        <WidgetExpander label="합성 글" icon="view_list" open={false} onToggle={press} dataKey="demo" staleSlow="true">
          {body}
        </WidgetExpander>
      ),
      'st 펼침': (
        <WidgetExpander label="합성 글" open onToggle={press}>
          {body}
        </WidgetExpander>
      ),
      'stl 접힘': (
        <LikeExpander label="합성 글" open={false} onToggle={press} name="demo">
          {body}
        </LikeExpander>
      ),
      'stl 펼침': (
        <LikeExpander label="합성 글" open onToggle={press}>
          {body}
        </LikeExpander>
      ),
      'calc 접힘': (
        <CalcExpander label="합성 글" open={false} onToggle={press} name="demo">
          {body}
        </CalcExpander>
      ),
      'calc 펼침': (
        <CalcExpander label="합성 글" open onToggle={press} name="demo">
          {body}
        </CalcExpander>
      ),
      'stc 접힘 · 낡음': (
        <TargetExpander label="합성 글" open={false} onToggle={press} testId="demo-id" staleSlow="true">
          {body}
        </TargetExpander>
      ),
      'stc 펼침': (
        <TargetExpander label="합성 글" open onToggle={press}>
          {body}
        </TargetExpander>
      ),
      'space 접힘': (
        <StExpander label="합성 글" open={false} testId="demo-id">
          {body}
        </StExpander>
      ),
      'space 펼침': (
        <StExpander label="합성 글" open>
          {body}
        </StExpander>
      ),
      'pcd 접힘 · 그림': (
        <DetailExpander label="합성 글" icon="table_rows" open={false} dataKey="demo" onToggle={press}>
          {body}
        </DetailExpander>
      ),
      'pcd 펼침': (
        <DetailExpander label="합성 글" open dataKey="demo" onToggle={press}>
          {body}
        </DetailExpander>
      ),
      'adm 접힘': (
        <AdminExpander title="합성 글" icon="history" name="demo">
          {body}
        </AdminExpander>
      ),
      'hs 접힘': (
        <Expander look="hs" icon="preview" label="현재 3행 확인" open={false} onToggle={press}>
          {body}
        </Expander>
      ),
      'hs 펼침': (
        <Expander look="hs" icon="preview" label="현재 3행 확인" open onToggle={press}>
          {body}
        </Expander>
      ),
      'shk 접힘 · 그림': (
        <ShorteningExpander title="합성 글" icon="alarm" open={false} onToggle={press} name="demo">
          {body}
        </ShorteningExpander>
      ),
      'shk 펼침': (
        <ShorteningExpander title="합성 글" open onToggle={press} name="demo">
          {body}
        </ShorteningExpander>
      ),
      'out 이름': (
        <Expander look="out" boxLabel="진척 DEMO_P01" name="demo" label={<b>DEMO_P01</b>}>
          {body}
        </Expander>
      ),
      'home 접힘': (
        <HomeExpander label="합성 글" name="demo" className="capa-home-summary">
          {body}
        </HomeExpander>
      ),
      'cs 접힘': (
        <Expander look="cs" label="달마다 보기" open={false} onToggle={press}>
          {body}
        </Expander>
      ),
      'cs 펼침': (
        <Expander look="cs" label="달마다 보기" open onToggle={press}>
          {body}
        </Expander>
      ),
    },
  },
  segmented: {
    looks: SEGMENTED_LOOKS,
    cases: {
      'stl 이름 보임': <LikeSegmented label="보기" options={AB} value="A" onChange={press} name="demo" />,
      'stl 이름 숨김 · 그림 · 촘촘': <LikeSegmented label="보기" labelHidden compact icons={{ B: 'edit' }} options={AB} value="B" onChange={press} />,
      'calc 풍선': <CalcSegmented label="표시 방식" help="풍선 글" options={AB} value="A" onPick={press} name="demo" />,
      'eq 못 세는 갈래': <EquipmentSegmented label="보기" options={AB} value="A" onChange={press} disabled={new Set(['B'])} testId="demo-id" />,
      'stc 보통': <TargetSegmented label="보기" options={AB} value="A" onChange={press} />,
      // 숨은 라디오를 걷고 누름 단추로 — 다른 묶음과 같은 글쇠(겉은 그대로).
      'pcd 보통': <DetailSegmented label="보기" options={LETTERS} value="a" dataKey="demo" onChange={press} />,
      'cs 풍선': <ConstraintSegmented name="demo" label="보기" help="풍선 글" options={TEXTS} value="a" onChange={press} />,
      'cs 잠김': <ConstraintSegmented name="demo" label="보기" disabled options={TEXTS} value="a" onChange={press} />,
      'home 이름 보임': <Segmented look="home" label="제품 비중 기준" labelShown name="demo" options={OPTIONS} value="A" onChange={press} />,
      'homeview 보통': <ViewSwitch block={views(false)} value="value" name="demo" label="표 보기" onChange={press} />,
      'homeview 잠김 · 까닭': <ViewSwitch block={views(true)} value="value" name="demo" label="표 보기" onChange={press} />,
      'homeview LOB': <LobChartSwitch block={lob(false)} box={box} store={homeStore} />,
      'homeview LOB 잠김': <LobChartSwitch block={lob(true)} box={box} store={homeStore} />,
      'kinds 적용 전 점': (
        <Segmented look="kinds" label="기준 정보 종류" name="demo" options={OPTIONS.map((option) => ({ ...option, pending: option.value === 'B' }))} value="A" onChange={press} />
      ),
      'lc 잠김': <Segmented look="lc" label="집계" name="demo" disabled options={OPTIONS} value="A" onChange={press} />,
      'shk 보통': <Segmented look="shk" label="현재 일정 기준" name="demo" options={OPTIONS} value="A" onChange={press} />,
      'space 풍선': <StSegmented label="현재 일정 기준" help="풍선 글" options={AB} value="A" onChange={press} testId="demo-id" />,
      'space 이름 보임': <Segmented look="space" label="C1" labelShown options={OPTIONS} value="A" onChange={press} />,
      'eqm 풍선': <Segmented look="eqm" label="볼 칸 묶음" testId="demo-id" options={OPTIONS.map((option) => ({ ...option, tip: '풍선 글' }))} value="A" onChange={press} />,
      'alarm 보통': <Segmented look="alarm" label="등급" options={OPTIONS} value="A" onChange={press} />,
    },
  },
  radio: {
    looks: RADIO_LOOKS,
    cases: {
      'stl 이름 · 곁글': (
        <LikeRadio
          label="리비전"
          options={[
            { value: 'a', label: 'r1', caption: '곁글' },
            { value: 'b', label: 'r2' },
          ]}
          value="a"
          onChange={press}
          name="demo"
        />
      ),
      'stlbare 보통': <Radio look="stlbare" label="등급" name="demo" options={OPTIONS} value="A" onChange={press} />,
      'space 풍선 · 잠긴 갈래': <StRadio label="색 기준" help="풍선 글" options={AB} value="A" onChange={press} disabledOptions={{ B: '까닭' }} testId="demo-id" />,
      'shk 보통': <Radio look="shk" label="목표 확보율" options={OPTIONS} value="A" onChange={press} />,
      'home 곁글': <Radio look="home" label="프리셋" name="demo" options={OPTIONS.map((option) => ({ ...option, caption: 'DEMO_P01' }))} value="A" onChange={press} />,
    },
  },
  pills: {
    looks: PILLS_LOOKS,
    cases: {
      'pcd 여럿': <DetailPills label="표시" options={LETTERS} selected={['a']} dataKey="demo" onToggle={press} />,
      'space 하나': <StPills label="이 층 공정" help="풍선 글" options={TEXTS} value="a" onChange={press} testId="demo-id" />,
      'cs 보통': <Pills look="cs" tone="plain" label="UPEH" options={OPTIONS} selected={['A']} onPress={press} />,
      'cs 잠김': <Pills look="cs" tone="plain" label="UPEH" options={OPTIONS} selected={['A']} disabled onPress={press} />,
      'eqm 보통': <Pills look="eqm" id="x" label="단계" options={OPTIONS} selected={['A']} onPress={press} />,
      'home 칠함 · 점선 · 잠김': (
        <Pills
          look="home"
          label="주요 Case"
          name="demo"
          columns={2}
          options={[
            { value: 'a', name: 'p1', label: 'A', help: '풍선 글' },
            { value: 'b', name: 'p2', label: 'B', dashed: true, disabled: true, help: null },
          ]}
          selected={['a']}
          onPress={press}
        />
      ),
    },
  },
  tabs: {
    looks: TABS_LOOKS,
    cases: {
      'stl 그림': (
        <LikeTabs
          label="시나리오 관리 탭"
          tabs={[
            { key: 'a', label: 'A', icon: 'list' },
            { key: 'b', label: 'B' },
          ]}
          value="a"
          onChange={press}
        />
      ),
      'calc 보통': (
        <InnerTabs
          tabs={[
            { label: 'A', icon: 'list' },
            { label: 'B', icon: 'table' },
          ]}
          active="A"
          onPick={press}
        />
      ),
      'eq 점': (
        <ScreenTabs
          label="가용설비 현황"
          items={[
            { id: 'a', label: 'A', icon: 'list' },
            { id: 'b', label: 'B', icon: 'table' },
          ]}
          value="a"
          dots={new Set(['b'] as const)}
          onChange={press}
          testId="demo-id"
        />
      ),
      'hs 점': (
        <Tabs look="hs" label="HOME 설정" items={AB.map((label, index) => ({ key: label, label, icon: 'list', name: `demo_${index}`, pending: index ? '저장 안 함' : undefined }))} value="A" onChange={press} />
      ),
      'lc 적용 전': (
        <Tabs
          look="lc"
          label="부하 환산"
          name="demo"
          staleSlow="true"
          items={AB.map((label, index) => ({ key: label, label, icon: 'list', id: `t_${label}`, panel: `p_${label}`, pending: index ? '적용 전 편집 있음' : undefined }))}
          value="A"
          onChange={press}
        />
      ),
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
