// Purpose: Admin 「설정 판 이력」 면(보드 답 D4-B 나) — 공용 설정 다섯의 판 한 표(설정 · 판 · 저장 시각 · 출처 · 바뀐 줄), 설정 고름, 줄을 누르면 그 설정의 편집 면으로.
// 값은 창구 GET /admin/setting-history(api/setting_history)가 새것 먼저 싣는다. 편집 면 곁의 판 이력 표(부하 예외 · 부대공정)는 그대로다.
// 줄 누름 · Enter 는 공용 읽기 표 줄 링크(views-23)다. 설정을 고르면 그 설정 줄만 보이고, 내려받기(CSV)는 「모두」 일 때만(표 전체 바이트).
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Segmented } from '../../ui/stlike/stlike.tsx'
import '../../ui/stlike/stlike.css'
import { SCREEN, type RawTable } from './api.ts'
import { toTable } from './tabs.tsx'

/** 목록 줄 이름 — 이력 무리 둘째 줄(새 이름 — 보드 답 D4-A · D4-B). */
export const SETTING_HISTORY = '설정 판 이력'
export const SETTING_HISTORY_BLOCK = `${SCREEN}/setting_history`
export const SETTING_HISTORY_KEY = [SCREEN, 'setting_history'] as const
const ALL = '모두'

export type SettingHistory = {
  title: string
  table: RawTable
  /** 줄마다 갈 곳(목록 줄 이름). */
  targets: string[]
  /** 줄이 있는 설정(차례 그대로). */
  settings: string[]
  count: number
  last: string
}

export function useSettingHistory(enabled: boolean) {
  return useQuery({
    queryKey: SETTING_HISTORY_KEY,
    queryFn: () => getJson<{ blocks: Record<string, SettingHistory> }>('/admin/setting-history'),
    staleTime: 30_000,
    enabled,
    retry: false,
  })
}

/** 고른 설정의 줄만(원래 차례) — 「모두」 면 그대로. */
export function filtered(history: SettingHistory, pick: string): { table: RawTable; targets: string[] } {
  if (pick === ALL || !history.settings.includes(pick)) return { table: history.table, targets: history.targets }
  const keep = history.targets.map((target, index) => (target === pick ? index : -1)).filter((index) => index >= 0)
  return {
    table: { columns: history.table.columns, rows: keep.map((index) => history.table.rows[index]!) },
    targets: keep.map((index) => history.targets[index]!),
  }
}

export function SettingHistoryPane(props: { enabled: boolean; onOpen: (target: string) => void }) {
  const query = useSettingHistory(props.enabled)
  const history = query.data?.blocks[SETTING_HISTORY_BLOCK]
  const [pick, setPick] = useScreenValue(SCREEN, 'setting_history.pick', ALL)
  if (query.isError) return <p className="adm-caption">설정 판 이력을 읽지 못했습니다</p>
  if (!history) return query.isLoading ? <LoadingLine /> : null
  const options = [ALL, ...history.settings]
  const chosen = options.includes(pick) ? pick : ALL
  const shown = filtered(history, chosen)
  const caption = [`설정 ${history.settings.length}`, `판 ${history.count.toLocaleString('en-US')}`, ...(history.last ? [`마지막 ${history.last}`] : [])].join(' · ')
  return (
    <div className="adm-pane-diag" data-key="admin_area_setting_history">
      <div className="adm-heading-row adm-pane-head">
        <div className="adm-heading-box">
          <h2 className="adm-pane-title">{history.title}</h2>
          <span className="adm-caption adm-version" title={caption}>
            {caption}
          </span>
        </div>
      </div>
      {history.settings.length > 1 ? (
        <Segmented label="설정" labelHidden options={options} value={chosen} onChange={setPick} name="admin_area_setting_history_pick" compact />
      ) : null}
      <DataTable
        screen={SCREEN}
        name="setting_history"
        table={toTable(shown.table)}
        label={history.title}
        {...(chosen === ALL ? {} : { csv: null })}
        rowLink={(row) => {
          const target = shown.targets[row]
          return target ? () => props.onOpen(target) : null
        }}
        rowLinkLabel={(row) => `${shown.targets[row] ?? ''} 편집으로`}
      />
    </div>
  )
}
