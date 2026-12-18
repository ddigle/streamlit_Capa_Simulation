// Purpose: 화면 단추 부품이 공용 단추(옛 겉 look)로 그려도 짜임 · 클래스 · 표지 · 풍선 길이 옮기기 전 그대로인지 — 옛 겉 모두를 상태별로 그려 낸 글을 표(옮기기 전 코드로 뜬 것)와 견주고, 글로는 안 보이는 풍선 여는 칸 · 누르면 걷힘을 열어 본다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { createElement, type ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GridStore } from '../../grid/model/store.ts'
import { KeysButton } from '../../grid/view/GridToolbar.tsx'
import { HideColumnsButton } from '../../grid/view/HideColumns.tsx'
import { Button as Admin, LinkButton } from '../../screens/admin_area/parts.tsx'
import { DownloadButton, WideButton } from '../../screens/calculation_result/controls.tsx'
import { Button as HomeSettings } from '../../screens/home_settings/parts.tsx'
import { TertiaryButton } from '../../screens/process_capa_detail/Controls.tsx'
import { TipButton } from '../../screens/reference_data/index.tsx'
import { StButton as Space } from '../../screens/space_status/widgets.tsx'
import { CopyButton } from '../../shell/StopPanel.tsx'
import { DataPanel, PANEL_ROWS } from '../../space3d/DataPanel.tsx'
import { DEMO_FLOORS, demoFloor1FData } from '../../space3d/fixtures.ts'
import { buildScene } from '../../space3d/scene.ts'
import Space3DView from '../../space3d/Space3DView.tsx'
import { Button as Widget } from '../controls.tsx'
import { ToolButton } from '../DataTable.tsx'
import { StButton } from '../stlike/stlike.tsx'
import { TIP_DELAY_FALLBACK_MS } from '../Tip.tsx'
import { Button, BUTTON_LOOKS } from './Button.tsx'
import { LOOK_TABLE } from './buttonLooks.table.ts'

// 3D 보기는 둘레 단추만 본다 — 그리는 쪽은 아무것도 하지 않는 가짜.
vi.mock('../../space3d/renderer.ts', () => ({
  createViewer: () => ({
    ...Object.fromEntries(['setScene', 'setTheme', 'setMode', 'setPose', 'orbit', 'setHighlight', 'setPins', 'resize', 'render', 'dispose'].map((name) => [name, () => undefined])),
    project: () => ({ x: 0, y: 0, visible: false }),
    pickAt: () => null,
    pinScreens: () => [],
    info: { drawCalls: 0, triangles: 0, frameMs: 0 },
  }),
}))

afterEach(() => {
  vi.useRealTimers()
  cleanup()
})

const press = () => undefined
/** 화면 조각 안의 단추 하나 — 조각을 그리고 그 단추만 견준다. `pressed` 는 한 번 누른 뒤(판 열림 · 켬 · 펼침). */
type Inside = { draw: ReactElement; find: string; pressed?: boolean }

/** 편집 표 「열 n개 숨김」 — 칸 넷(분류 둘 · 달 둘)짜리 합성 표. */
function hideColumns(hidden: number[]): ReactElement {
  const store = new GridStore({
    table: 'RQ_DEMO',
    title: 'DEMO',
    keyCols: [{ name: '공정' }, { name: 'Area' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'percent', digits: 2, int: false, min: 0, max: 1, blankZero: false },
    rows: 1,
    keys: ['DEMO_P01\u001fDEMO'],
    keyText: [['DEMO_P01'], ['DEMO']],
    values: [[0.9, 0.8]],
    texts: {},
  })
  return <HideColumnsButton store={store} texts={null} columns={{ hidden, setHidden: press }} dataKey="demo" />
}
const view3d = <Space3DView data={demoFloor1FData()} floors={DEMO_FLOORS} theme="light" arrivalFrom={null} onTravel={press} onNotice={press} onUnavailable={press} />
/** 데이터 창 — 상태 줄이 접기 수보다 셋 많은 설비. */
function manyFacts(): ReactElement {
  const unit = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS }).units[0]
  if (!unit) throw new Error('합성 층에 설비가 없다')
  return <DataPanel unit={{ ...unit, stage: '', facts: Array.from({ length: PANEL_ROWS + 3 }, (_, n) => ({ name: `DEMO ${n}`, value: String(n) })) }} distance={3} />
}

const CASES: Record<string, ReactElement | Inside> = {
  'st 보통': <Widget label="적용" icon="check" onClick={press} dataKey="demo" />,
  'st 주 · 넓힘 · 제출': <Widget label="올리기" kind="primary" width="stretch" type="submit" />,
  'st 풍선 · 잠김': <Widget label="지우기" kind="tertiary" help="까닭 글" disabled onClick={press} />,
  'st 일하는 중': <Widget label="저장" icon="save" busy />,
  'stl 보통': <StButton name="demo">불러오기</StButton>,
  'stl 주 · 위험 · 넓힘': (
    <StButton kind="primary" danger stretch icon="delete" testId="demo-id">
      삭제
    </StButton>
  ),
  'stl 까닭 잠김': (
    <StButton disabled help="리비전을 고르세요" name="demo">
      보관
    </StButton>
  ),
  'stl 까닭 없는 잠김': <StButton disabled>보관</StButton>,
  'stl 일하는 중': (
    <StButton kind="tertiary" busy icon="save">
      저장
    </StButton>
  ),
  'adm 보통': <Admin label="새로 고침" icon="refresh" name="demo" onClick={press} />,
  'adm 풍선 잠김': <Admin label="적용" kind="primary" disabled help="글 칸이 비었습니다" />,
  'adm 글 줄임': <Admin label="Excel 붙여넣기" cut="Excel " type="submit" />,
  'admlink 보통': <LinkButton label="CSV 다운로드" icon="download" href="/demo.csv" name="demo" />,
  'admlink 글 줄임': <LinkButton label="CSV 다운로드" cut=" 다운로드" href="/demo.csv" />,
  'hs 보통': <HomeSettings label="저장" icon="save" primary onClick={press} name="demo" />,
  'hs 풍선 잠김': <HomeSettings label="비우기" disabled tip="비울 것이 없습니다" onClick={press} />,
  'hs 일하는 중': <HomeSettings label="저장" icon="save" busy onClick={press} />,
  'space 보통': <Space label="맞춤" onClick={press} testId="demo-id" />,
  'space 주 · 넓힘 · 풍선 잠김': <Space label="배치 저장" icon="save" kind="primary" stretch disabled help="바뀐 것이 없습니다" />,
  'calc 작은 고리': <DownloadButton label="CSV" href="/demo.csv" file="demo.csv" name="demo" />,
  'calc 고리': <DownloadButton label="CSV" href="/demo.csv" file="demo.csv" name="demo" full />,
  'calc 넓은 단추': <WideButton label="모두 지우기" icon="filter_alt_off" onClick={press} name="demo" disabled />,
  'pcd 보통': <TertiaryButton label="이 공정 제약 시뮬레이션" icon="call_split" dataKey="demo" onClick={press} />,
  'pcd 그림만 · 풍선 잠김': <TertiaryButton label="앞 미달 달" icon="chevron_left" srOnlyLabel help="앞 달이 없습니다" disabled className="pcd-step" />,
  'capa 풍선': <TipButton className="capa-button capa-button-primary" dataKey="demo" help="적용 글" icon="check" label="적용" onClick={press} />,
  'capa 풍선 없음 · 잠김': <TipButton className="capa-button" dataKey="demo" help={null} icon="undo" label="되돌리기" disabled onClick={press} />,
  'tool 보통': <ToolButton label="찾기" icon="search" dataKey="demo" onClick={press} />,
  'tool 값 표지 · 여는 단추': <ToolButton label="칸 보이기" icon="visibility" expanded count={2} onClick={press} />,
  'bar 보통': <Button look="bar" iconOnly label="찾기" icon="search" name="demo" onClick={press} />,
  'bar 잠김': <Button look="bar" iconOnly label="줄 더하기" icon="add" name="demo" disabled onClick={press} />,
  'bar 값 표지 · 여는 단추': <Button look="bar" iconOnly label="칸 보이기 · 숨기기" icon="visibility" name="demo" expanded count={2} onClick={press} />,
  'pick 보통': { draw: hideColumns([]), find: '[data-key=demo]' },
  'pick 숨긴 수 · 열림': { draw: hideColumns([1, 2]), find: '[data-key=demo]', pressed: true },
  'glyph 보통': { draw: <KeysButton texts={null} />, find: '[data-key=cg-keys]' },
  'glyph 열림': { draw: <KeysButton texts={null} />, find: '[data-key=cg-keys]', pressed: true },
  'copy 보통': <CopyButton text="DEMO" label="진단 글 복사" title="메신저에 붙여 넣을 글" copied="복사함" manual="직접 복사" />,
  'map3d 끔': { draw: view3d, find: '[data-testid=capa-space3d-map-toggle]' },
  'map3d 켬': { draw: view3d, find: '[data-testid=capa-space3d-map-toggle]', pressed: true },
  'more3d 접힘': { draw: manyFacts(), find: '.capa-space3d-more' },
  'more3d 펼침': { draw: manyFacts(), find: '.capa-space3d-more', pressed: true },
}

/** 그려 낸 글 — React 가 매긴 id 만 같은 이름으로. */
function markup(item: ReactElement | Inside): string {
  const inside = 'find' in item ? item : null
  const view = render(createElement('div', null, inside ? inside.draw : (item as ReactElement)))
  const root = view.container.firstElementChild as HTMLElement
  const found = () => root.querySelector(inside?.find ?? '') as HTMLElement
  if (inside?.pressed) fireEvent.click(found())
  const html = inside ? found().outerHTML : root.innerHTML
  view.unmount()
  return html.replace(/(\s)(id|aria-describedby|aria-controls)="[^"]*"/g, '$1$2="ID"')
}

/** 속성 차례를 보지 않는 견줌. */
const canon = (html: string) => html.replace(/<([a-z0-9]+)((?:\s[^<>]*?)?)>/g, (_whole, tag: string, attrs: string) => `<${tag} ${(attrs.match(/[\w-]+(?:="[^"]*")?/g) ?? []).sort().join(' ')}>`)

describe('화면 단추 부품의 옛 겉', () => {
  it('표는 장면마다 한 줄이다', () => {
    expect(Object.keys(LOOK_TABLE)).toEqual(Object.keys(CASES))
  })

  it('옛 겉마다 장면이 있다(장면 이름의 첫 낱말이 겉)', () => {
    const drawn = new Set(Object.keys(CASES).map((name) => name.split(' ')[0]))
    expect([...drawn].sort()).toEqual(BUTTON_LOOKS.filter((look) => look !== 'kit').sort())
  })

  it.each(Object.keys(CASES))('%s', (name) => {
    expect(canon(markup(CASES[name] as ReactElement | Inside))).toBe(canon(LOOK_TABLE[name] ?? ''))
  })

  /** 그 칸에 마우스를 올려 앱 전체 풍선 지연만큼 기다린 뒤의 풍선 — 뜨지 않으면 null. */
  function hover(at: Element): Element | null {
    fireEvent.pointerEnter(at, { pointerType: 'mouse' })
    act(() => vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS))
    return document.querySelector('[role=tooltip]:not([hidden])')
  }

  // 꺼진 단추는 마우스 사건을 내지 않아 감싼 칸이 풍선을 연다 — 그려 낸 글은 같으므로 손잡이가 어디 달렸는지는 올려 봐야 안다.
  it.each([
    ['st 풍선 · 잠김', '감싼 칸', '까닭 글'],
    ['stl 까닭 잠김', '감싼 칸', '리비전을 고르세요'],
    ['adm 풍선 잠김', '감싼 칸', '글 칸이 비었습니다'],
    ['admlink 글 줄임', '감싼 칸', 'CSV 다운로드'],
    ['hs 풍선 잠김', '감싼 칸', '비울 것이 없습니다'],
    ['pcd 그림만 · 풍선 잠김', '감싼 칸', '앞 달이 없습니다'],
    ['bar 잠김', '감싼 칸', '줄 더하기'],
    ['space 주 · 넓힘 · 풍선 잠김', '단추', '바뀐 것이 없습니다'],
    ['capa 풍선', '단추', '적용 글'],
    ['tool 보통', '단추', '찾기'],
  ] as const)('%s — 풍선은 %s 이 연다', (name, host, text) => {
    vi.useFakeTimers()
    const { container } = render(CASES[name] as ReactElement)
    const button = container.querySelector('button, a') as HTMLElement
    const wrap = button.parentElement as HTMLElement
    expect(wrap === container).toBe(host === '단추')
    expect(hover(host === '단추' ? button : wrap)?.textContent).toBe(text)
  })

  it.each(['bar 보통', 'tool 보통'])('%s — 도구 단추는 누르면 풍선이 걷힌다', (name) => {
    vi.useFakeTimers()
    const { container } = render(CASES[name] as ReactElement)
    const button = container.querySelector('button') as HTMLElement
    expect(hover(name.startsWith('bar') ? (button.parentElement as HTMLElement) : button)?.textContent).toBe('찾기')
    fireEvent.click(button)
    expect(document.querySelector('[role=tooltip]:not([hidden])')).toBeNull()
  })
})
