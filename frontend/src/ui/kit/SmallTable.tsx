// Purpose: 공용 작은 표(규격 K3 small) — 팝업 · 옆 판 · Alarm 줄 안에 서는 읽기 전용 표 한 벌: 머리 줄 · 본문 줄 · 수 칸 오른쪽 맞춤 · 굴림 상자. 정렬 · 찾기 · 내려받기가 있는 표는 공용 읽기 표(ui/DataTable)다.
// 머리 줄은 굴려도 남는다(규격 겉 — 굴림 상자 안에서 붙음). look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴
// 바뀜 0 으로 한 벌에 모으고(팝업 · 단추 선례), 겉 입힘(규격 ④)에서 'kit' 하나로 걷는다.
import './smallTable.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type SmallTableLook = 'kit' | LegacySmallTableLook
export type LegacySmallTableLook = 'import' | 'mini' | 'st' | 'hs' | 'shk' | 'alarm'

/** 머리 칸 — 풀이(help)가 있으면 이름과 풀이. */
export type SmallColumn = string | { name: string; help?: string | undefined }
/** 본문 칸 — 값 그대로(수는 오른쪽 맞춤), 보이는 글이 값과 다르면 글과 수인지. */
export type SmallCell = string | number | null | undefined | { text: string; num: boolean }

type SmallTableVariant = {
  columns: readonly SmallColumn[]
  rows: readonly (readonly SmallCell[])[]
  /** 표 접근성 이름 — 표 위 제목이 말하면 생략. */
  label?: string | undefined
  name?: string | undefined
}
export type SmallTableProps = SmallTableVariant &
  (
    | { look?: 'kit' | undefined; /** 줄 높이 단계 — 표 종류마다 한 단계(촘촘 27 · 보통 30 · 넉넉 34). */ row?: 'compact' | 'regular' | 'relaxed' | undefined }
    | { look: LegacySmallTableLook; row?: never }
  )

type Skin = {
  /** 굴림 상자 — 없으면 표만. */
  wrap?: string
  /** 굴림 상자를 키보드로도 굴리나(Tab 이 닿음). */
  keys?: boolean
  table?: string
  /** 수 칸 표지. */
  num?: 'align' | 'class'
}
const SKINS: Record<SmallTableLook, Skin> = {
  kit: { wrap: 'kit-table', keys: true, num: 'align' },
  import: { wrap: 'eq-import-scroll', table: 'eq-import-table' },
  mini: { table: 'eqm-mini' },
  st: { wrap: 'capa-st-mini-table' },
  hs: { wrap: 'hs-table-scroll hs-table-tall', table: 'hs-table', num: 'align' },
  shk: { wrap: 'shk-records-wrap', table: 'shk-records' },
  alarm: { wrap: 'capa-alarm-tscroll', keys: true, num: 'class' },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const SMALL_TABLE_LOOKS = Object.keys(SKINS) as SmallTableLook[]

const isNumber = (cell: SmallCell): boolean => (typeof cell === 'object' && cell !== null ? cell.num : typeof cell === 'number')
const isBlank = (cell: SmallCell): boolean => cell === null || cell === undefined || (typeof cell === 'object' ? cell.text : cell) === ''

export function SmallTable(props: SmallTableProps) {
  const skin = SKINS[props.look ?? 'kit']
  // 수만 든 칸의 머리는 값과 같은 쪽(오른쪽)에 선다 — 규격 겉만(옛 겉은 지금대로 왼쪽).
  const numeric = props.columns.map((_, at) => !props.look && props.rows.some((row) => isNumber(row[at])) && props.rows.every((row) => isNumber(row[at]) || isBlank(row[at])))
  const table = (
    <table className={skin.table} aria-label={props.label} data-key={props.name}>
      <thead>
        <tr>
          {props.columns.map((column, at) => {
            const { name, help } = typeof column === 'string' ? { name: column, help: undefined } : column
            return (
              <th key={name} scope="col" data-align={numeric[at] ? 'right' : undefined} className={help ? 'is-hint' : undefined} title={help || undefined}>
                {name}
              </th>
            )
          })}
        </tr>
      </thead>
      <tbody>
        {props.rows.map((row, index) => (
          // oxlint-disable-next-line react/no-array-index-key -- 줄 이름이 없는 보기 표(줄을 옮기지 않는다)
          <tr key={index}>
            {row.map((cell, at) => {
              const shown = typeof cell === 'object' && cell !== null ? cell : { text: cell === null || cell === undefined ? '' : String(cell), num: isNumber(cell) }
              return (
                <td
                  // oxlint-disable-next-line react/no-array-index-key -- 칸 차례가 곧 칸 이름
                  key={at}
                  className={skin.num === 'class' && shown.num ? 'is-num' : undefined}
                  data-align={skin.num === 'align' && shown.num ? 'right' : undefined}
                >
                  {shown.text}
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
  if (!skin.wrap) return table
  return (
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 굴림 상자는 키보드로도 굴린다
    <div className={skin.wrap} tabIndex={skin.keys ? 0 : undefined} data-row={props.look ? undefined : (props.row ?? 'regular')}>
      {table}
    </div>
  )
}
