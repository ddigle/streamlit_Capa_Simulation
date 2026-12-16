// Purpose: 계층 월 표 — 서버가 지은 보이는 표(api/month_table.py)를 공용 달 · 주차 표(ui/kit/PeriodTable 옛 겉 calc — 분류 칸 · 달 칸 HTML 표 둘)로 그린다(나중 결정 D3 「단순 월 표는 HTML 표」 권장안).
// 지금 render_split_scroll_table(Plotly 표 쌍)과 같은 꼴: 분류 칸(서버가 준 px 폭)과 달 칸(100px · 가로 스크롤)이 나란한 두 칸이고, 칸마다
// 위에 손수 가로 막대(ui/HScrollbar — 지금 horizontal_scrollbar, 높이 10px · 넘치지 않으면 길만 숨고 칸 높이는 남아 두 표 첫 행이 맞음)를
// 얹고 상자 자체 막대는 숨긴다. 분류 칸 폭은 px 로 못박되, 본문이 분류 폭 + 달 두 칸(200px)보다 좁으면 같은 비율로 주고(바닥 = 가장 넓은
// 칸이 좌우 여백을 다 내준 폭), 달 칸이 80px 만 남으면 분류 칸이 더 좁아지며 제 칸 안에서 바닥 폭을 지킨 채 제 막대로 스크롤한다
// (지금 split_scroll_columns_style · min_width_scroll_rules — 셈은 ui/kit/periodWidths). 머리 = 줄 27px(줄 높이 촘촘 단계 — views-01), 맨 앞 분류가
// 바뀔 때마다 줄무늬, 묶음 경계는 바뀐 분류 칸부터 깊을수록 가는 선, 분기가 바뀌는 달 경계는 굵은 선. 칸 글은 서버 글 그대로다(결정 4). 달 칸 가로
// 자리는 화면 값 칸에 두어 탭을 다녀와도 남는다. 보는 화면이라 페이지째 구르되, 두 칸의 손잡이와 머리 줄은 탭 줄 밑에 붙는다(ui/pageHead —
// UI-DAT-13 가칭 · 보드 답 D3-FIT 줄 3).
import { hrefFor } from '../../router/router.ts'
import { mayOpen } from '../../shell/navigate.ts'
import { useApp } from '../../state/app.ts'
import { noteLeft } from '../../state/returnFocus.ts'
import { PeriodTable } from '../../ui/kit/PeriodTable.tsx'
import { quarterEdge } from '../../ui/kit/periodWidths.ts'
import { monthText, newMonthColumns, useScreenFetching } from '../../ui/newColumns.ts'

export type MonthCell = { value: string | number | null; text: string }

/** 분류 칸 표 끝 붙박이 칸(개편 views-07 — 확보율 표 「미달 첫 달」, kind first_short) — 줄은 표 줄 차례, 글은 서버 판정 그대로.
 *  `links` 는 그 칸 글의 갈 곳(원본 공정 · 그 달, 빈칸은 null — views-08). */
export type MonthTableTail = { label: string; kind: 'first_short'; px: number; cells: MonthCell[]; links?: ({ process: string; month: number } | null)[] }

/** 「미달 첫 달」 칸 글을 누르면 공정 Capa 상세를 그 공정 · 그 달로 연다(개편 views-08 — 갈 곳 하나라 메뉴 없이 곧바로, 주소 `from=calc`
 *  가 출처 띠 · 「← 산출 결과」 를 세운다). 탭 상한이면 TAB-01 만 — 이 화면은 살아 있어 돌아오면 가로 스크롤 · 접힘 그대로. */
function openDetail(link: { process: string; month: number }): void {
  if (!mayOpen('process_capa_detail')) return
  window.history.pushState(null, '', hrefFor('process_capa_detail', { process: link.process, month: String(link.month), from: 'calc' }))
  window.dispatchEvent(new PopStateEvent('popstate'))
}

export type MonthTableBlock = {
  columns: { name: string; label: string; kind: 'class' | 'month' }[]
  rows: MonthCell[][]
  classes: number
  widths: number[]
  groups: number[]
  bounds: [number, number][]
  format: { decimals: number; kind: 'number' | 'percent' }
  page: { size: number; index: number; total: number; options: string[] } | null
  tail?: MonthTableTail
}

export function MonthTable(props: { screen: string; name: string; table: MonthTableBlock }) {
  const { screen, name, table } = props
  const { tail, classes } = table
  const months = table.columns.slice(classes)
  const names = months.map((column) => column.name)
  // 다시 받는 동안(조회기간을 늘림) 새로 생길 달 열 — 회색 뼈대로 앞뒤에 먼저 세우고, 받으면 서버 열로 갈아 낀다(있던 칸은 흐림 그대로).
  const fetching = useScreenFetching(screen)
  const period = useApp((state) => state.period)
  const fresh = newMonthColumns(names, period, fetching)
  const before = fresh.filter((month) => month < (names[0] ?? ''))
  const bounds = new Map(table.bounds)
  // 붙박이 끝 칸(개편 views-07)은 분류 칸 표 안 마지막 칸 — 그 폭만큼 분류 칸 자리가 넓어지고 달 칸 표가 좁아진다.
  const labels = [
    ...table.columns.slice(0, classes).map((column, index) => ({ name: column.name, label: column.label, width: table.widths[index] ?? 0 })),
    ...(tail ? [{ name: tail.kind, label: tail.label, width: tail.px, kind: tail.kind }] : []),
  ]
  return (
    <PeriodTable
      look="calc"
      screen={screen}
      name={name}
      labels={labels}
      periods={months.map((column, index) => ({ name: column.name, label: column.label, strong: quarterEdge(names, index) }))}
      skeleton={{ before, after: fresh.filter((month) => !before.includes(month)), label: monthText }}
      rows={table.rows.map((row, at) => ({
        names: [
          ...row.slice(0, classes).map((cell) => ({ text: cell.text, title: cell.text })),
          ...(tail
            ? [
                {
                  text: tail.cells[at]?.text ?? '',
                  node: <TailText text={tail.cells[at]?.text ?? ''} link={tail.links?.[at] ?? null} label={row[classes - 1]?.text ?? ''} screen={screen} returnKey={`${name}:${at}`} />,
                },
              ]
            : []),
        ],
        values: row.slice(classes).map((cell) => cell.text),
        group: table.groups[at] ?? 0,
        bound: bounds.get(at) ?? null,
      }))}
    />
  )
}

/** 「미달 첫 달」 칸 글 — 갈 곳이 있으면 링크 단추(Tab 이 닿고 Enter · Space 는 단추 기본), 빈칸 · 갈 곳 없음은 글만. 누르면 그 화면 · 칸 열쇠와
 *  갈 곳(`data-return-to` — 줄 정체 = 공정. 이 표는 한 줄이 공정 하나이고 달은 그 칸 값일 뿐이라 달은 넣지 않는다)을 적어 두어 상세의 「← 산출
 *  결과」 로 돌아오면 이 단추에 초점이 돌아온다 — 그 사이 표가 새 답으로 바뀌어 이 차례에 다른 공정이 서면 그 단추에는 주지 않고, 같은 공정 줄은
 *  미달 첫 달만 바뀌어도(조회기간 · 리비전) 그 줄 단추에 준다(state/returnFocus — 개편 views-23 · F38). */
function TailText(props: { text: string; link: { process: string; month: number } | null; label: string; screen: string; returnKey: string }) {
  const { link } = props
  if (!link || !props.text) return <>{props.text}</>
  return (
    <button
      type="button"
      className="calc-mt-tail-link"
      data-key="calc_first_short_link"
      data-return-key={props.returnKey}
      data-return-to={link.process}
      aria-label={`${props.label} ${props.text} 공정 Capa 상세 열기`}
      onClick={() => {
        noteLeft(props.screen, props.returnKey, link.process)
        openDetail(link)
      }}
    >
      {props.text}
    </button>
  )
}
