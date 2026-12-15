// Purpose: 화면 단추 부품이 공용 단추(옛 겉 look)로 그려도 짜임 · 클래스 · 표지 · 풍선 길이 옮기기 전 그대로인지 — 겉마다 상태별로 그려 낸 글을 표(옮기기 전 코드로 뜬 것)와 견준다.
import { cleanup, render } from '@testing-library/react'
import { createElement, type ReactElement } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Button as Admin, LinkButton } from '../../screens/admin_area/parts.tsx'
import { DownloadButton, WideButton } from '../../screens/calculation_result/controls.tsx'
import { Button as HomeSettings } from '../../screens/home_settings/parts.tsx'
import { TertiaryButton } from '../../screens/process_capa_detail/Controls.tsx'
import { TipButton } from '../../screens/reference_data/index.tsx'
import { StButton as Space } from '../../screens/space_status/widgets.tsx'
import { Button as Widget } from '../controls.tsx'
import { ToolButton } from '../DataTable.tsx'
import { StButton } from '../stlike/stlike.tsx'
import { LOOK_TABLE } from './buttonLooks.table.ts'

afterEach(cleanup)

const press = () => undefined
const CASES: Record<string, ReactElement> = {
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
  'adm 고리': <LinkButton label="CSV 다운로드" icon="download" href="/demo.csv" name="demo" />,
  'adm 고리 글 줄임': <LinkButton label="CSV 다운로드" cut=" 다운로드" href="/demo.csv" />,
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
}

/** 그려 낸 글 — React 가 매긴 id 만 같은 이름으로. */
function markup(element: ReactElement): string {
  const view = render(createElement('div', null, element))
  const html = (view.container.firstElementChild as HTMLElement).innerHTML
  view.unmount()
  return html.replace(/(\s)(id|aria-describedby)="[^"]*"/g, '$1$2="ID"')
}

/** 속성 차례를 보지 않는 견줌. */
const canon = (html: string) => html.replace(/<([a-z0-9]+)((?:\s[^<>]*?)?)>/g, (_whole, tag: string, attrs: string) => `<${tag} ${(attrs.match(/[\w-]+(?:="[^"]*")?/g) ?? []).sort().join(' ')}>`)

describe('화면 단추 부품의 옛 겉', () => {
  it('표는 장면마다 한 줄이다', () => {
    expect(Object.keys(LOOK_TABLE)).toEqual(Object.keys(CASES))
  })

  it.each(Object.keys(CASES))('%s', (name) => {
    expect(canon(markup(CASES[name] as ReactElement))).toBe(canon(LOOK_TABLE[name] ?? ''))
  })
})
