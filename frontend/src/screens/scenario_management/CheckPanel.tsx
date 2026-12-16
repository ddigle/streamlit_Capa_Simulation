// Purpose: 「점검」 칸 — 연 시나리오의 리비전 표(r · 리비전명 · 계산 — 이 탭에서 센 리비전만 글, 나머지는 「—」)와 고른 리비전의 입력 점검.
// 칸 머리 「rN · 전체 기간 …」 · 묶음 줄(단계 · 이름 · 수 · 부제 · 「행 보기 / 행 접기」 · 「그 화면으로」 ·
// 펼친 앞 행 · 「넓게 보기」 · CSV) · 맨 아래 접힌 「규칙대로 셈에서 뺀 것」. 셈 · 글은 서버(지금 판정 함수 그대로)다.
// 펼친 앞 행 표는 지금 st.dataframe 짝인 공용 읽기 표(도구 막대 · 칸 자동 폭)이고, 표 앞 띄움은 지금 toolbar_clearance 자리다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import {
  checkCsvHref,
  useInputCheck,
  useWide,
  type CheckGroup,
  type CheckTable,
  type ListDraft,
  type RevisionsBlock,
  type ScenarioView,
} from '../../api/scenarioMgmt.ts'
import type { TableBlock } from '../../api/types.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Help, Notice as Place, Spinner, StButton } from '../../ui/stlike/stlike.tsx'
import { needsDiscard, useScenarioEdits } from '../../api/scenarioEdits.ts'
import { asTable, DISCARD_REFUSAL, errorText, goToScreen, loadRevision, SCREEN } from './common.ts'
import { ListGrid } from './ListGrid.tsx'
import { rowsOf } from './ListManagement.tsx'

type Calcs = Readonly<Record<string, { text: string; tone: string }>>

/** 표 앞 띄움 — 지금 점검 칸은 st.dataframe 앞에 toolbar_clearance(st.space 24px)를 두어 위 글(부제 · 규칙 묶음은 표 소제목) 아래와
 *  표 위 사이가 28.1px 다(두 앱 잰 값 — w10-tables d2). 새 칸은 그 사이에 이미 칸 사이가 있어(부제 → 묶음 줄 사이 2 · 표 칸 위 6 · 표 칸 안
 *  사이 4, 소제목 → 표 칸 안 사이 4 · 4) 띄움을 그만큼 줄여 같은 거리에 둔다. 묶음 줄 꼴을 지금 panel_style 로 맞춘 뒤(부제 아래 2.8)는 묶음
 *  표 칸 위 틈을 5.3 으로 줄여 부제 위 → 표 위 47.7(지금 잰 값 — w12-screens-misc check)을 지킨다(scenario.css). */
const PREVIEW_CLEARANCE_PX = { group: 16, rules: 20 } as const

/** 펼친 앞 행 — 지금 st.dataframe(hide_index · 칸 설정은 보일 이름만)과 같은 공용 읽기 표. 칸 폭은 지금 glide 자동 폭(머리 · 칸 글을 잼). */
function PreviewTable(props: { table: CheckTable; name: string; clearance: number }) {
  const base = asTable(props.table)
  const table: TableBlock = { ...base, columns: base.columns.map(({ width: _width, ...column }) => ({ ...column, auto: true })) }
  return (
    <>
      <div className="capa-table-room" aria-hidden="true" style={{ height: props.clearance }} />
      <DataTable screen={SCREEN} name={props.name} table={table} label={props.table.title} />
    </>
  )
}

export function CheckPanel(props: { view: ScenarioView; revisions: RevisionsBlock | undefined; draft: ListDraft; setDraft: (draft: ListDraft) => void }) {
  const { view, revisions, draft, setDraft } = props
  const texts = view.ui.texts
  const queryClient = useQueryClient()
  const loadedRevision = useApp((state) => state.revision)
  const edits = useScenarioEdits(loadedRevision, true)
  const [calcs, setCalcs] = useScreenValue<Calcs>(SCREEN, 'check_calcs', {})
  const [openGroups, setOpenGroups] = useScreenValue<readonly string[]>(SCREEN, 'check_open', [])
  const [, setTab] = useScreenValue<string>(SCREEN, 'tab', '')
  const [wide, setWide] = useState<{ group: string; table: number } | null>(null)
  const [failure, setFailure] = useState<string | null>(null)
  const owner = revisions?.owner ?? null
  const picked = revisions?.picked ?? null
  const target = owner && picked ? { scenario: owner, revision: picked } : null
  const check = useInputCheck(target)
  const wideView = useWide(target && wide ? { ...target, ...wide } : null)

  useEffect(() => {
    const data = check.data
    if (!data) return
    const held = calcs[data.revision_id]
    if (held && held.text === data.calculation.text && held.tone === data.calculation.tone) return
    setCalcs({ ...calcs, [data.revision_id]: data.calculation })
  }, [check.data, calcs, setCalcs])

  if (!revisions) return null
  if (!revisions.ids.length) return <Caption>{texts.check_empty}</Caption>

  const toggle = (key: string) =>
    setOpenGroups(openGroups.includes(key) ? openGroups.filter((item) => item !== key) : [...openGroups, key])

  const go = async (group: CheckGroup) => {
    const arrival = group.arrival
    if (!arrival || !owner || !picked) return
    setFailure(null)
    const samePage = arrival.path.endsWith('/scenario_management.py')
    if (!samePage && picked !== loadedRevision) {
      // 고른 리비전이 올라와 있지 않으면 먼저 불러온다(지금 「그 화면으로」). 미저장 편집이 있으면 버리지 않고 거부한다 — 확인은
      // 「상세」 칸 · 사이드바 시나리오 팝업의 「변경을 버리고 불러오기」 가 받는다.
      if (needsDiscard(edits.data)) {
        setFailure(DISCARD_REFUSAL)
        return
      }
      const failed = await loadRevision(queryClient, owner, picked)
      if (failed) {
        setFailure(failed)
        return
      }
    }
    if (samePage) {
      // 같은 화면의 탭(등록 때 뺀 원천 행 → DB 등록)은 탭만 바꾸고 불러오지 않는다.
      if (arrival.value) setTab(arrival.value)
      return
    }
    const href = arrival.path.replace(/^app_pages\//, '').replace(/\.py$/, '')
    goToScreen(arrival.path, href, arrival)
  }

  const rows = rowsOf({
    columns: [{ name: 'no' }, { name: 'name' }, { name: 'calc' }],
    rows: revisions.rows.map((row, index) => {
      const id = revisions.ids[index] ?? ''
      const calc = calcs[id]
      return [row[0] ?? { value: '', text: '' }, row[1] ?? { value: '', text: '' }, { value: calc?.text ?? '—', text: calc?.text ?? '—' }]
    }),
  })
  const tones = revisions.ids.map((id) => calcs[id]?.tone ?? 'none')
  const data = check.data && check.data.revision_id === picked ? check.data : undefined
  const groups = data?.groups ?? []
  const rules = groups.find((group) => group.rules)

  return (
    <div className="smg-check" data-key="scenario_input_check">
      <ListGrid
        label="리비전 점검"
        name="scenario_list_checks"
        columns={[
          { key: 'no', head: 'r', width: '44px' },
          { key: 'name', head: '리비전명', tip: true },
          { key: 'calc', head: '계산', width: '34%', tip: true },
        ]}
        rows={rows}
        ids={revisions.ids}
        selected={picked}
        readonly
        tones={tones}
        onSelect={(id) => setDraft({ ...draft, opened: owner, picked: id })}
      />
      {check.isFetching && !data ? <Spinner text={texts.check_spinner ?? ''} /> : null}
      {check.isError ? <Place kind="error">{errorText(check.error)}</Place> : null}
      {data ? (
        <div className="smg-check-body">
          <div className="smg-check-head">{data.head}</div>
          <div className="smg-check-groups" data-key="input_check_groups">
            {groups
              .filter((group) => !group.rules)
              .map((group) => {
                const expanded = openGroups.includes(group.key)
                return (
                  <div key={group.key} className="smg-check-group" data-key={`input_check_group_${group.key}`} data-level={group.level}>
                    <div className="smg-check-group-head">
                      <span className="smg-check-title">
                        {group.level_label ? <span className="smg-check-level">{group.level_label}</span> : null}
                        <span className="smg-check-name">{group.title}</span>
                        {group.count_text ? (
                          <span className="smg-check-count" data-none={!group.count || undefined}>
                            {group.count_text}
                          </span>
                        ) : null}
                      </span>
                      {group.has_rows ? (
                        <StButton kind="tertiary" onClick={() => toggle(group.key)}>
                          {expanded ? '행 접기' : '행 보기'}
                        </StButton>
                      ) : null}
                      {group.arrival ? (
                        <StButton
                          kind="tertiary"
                          help={picked === loadedRevision || group.arrival.path.endsWith('/scenario_management.py') ? null : texts.check_go_loads_help}
                          onClick={() => void go(group)}
                        >
                          그 화면으로
                        </StButton>
                      ) : null}
                    </div>
                    {group.subtitle ? (
                      <Caption>
                        {group.subtitle}
                        <Help text={group.tip} label="자세히" />
                      </Caption>
                    ) : null}
                    {expanded && group.has_rows
                      ? group.tables.map((table) => (
                          <div key={table.index} className="smg-check-table">
                            <PreviewTable table={table} name={`check_${group.key}_${table.index}`} clearance={PREVIEW_CLEARANCE_PX.group} />
                            <div className="smg-check-foot">
                              <Caption>
                                앞 {table.shown.toLocaleString()}행 · 전체 {table.total.toLocaleString()}행
                              </Caption>
                              <StButton kind="tertiary" onClick={() => setWide({ group: group.key, table: table.index })}>
                                {texts.check_wide}
                              </StButton>
                              <a className="smg-link" href={checkCsvHref(owner ?? '', picked ?? '', group.key, table.index)} download>
                                CSV
                              </a>
                            </div>
                          </div>
                        ))
                      : null}
                  </div>
                )
              })}
          </div>
          {rules ? (
            <div className="smg-check-rules" data-key="input_check_rules">
              <div className="smg-check-group-head">
                <StButton
                  kind="tertiary"
                  icon={openGroups.includes(rules.key) ? 'expand_more' : 'chevron_right'}
                  disabled={!rules.count}
                  help={rules.count ? null : texts.check_rules_empty_help}
                  onClick={() => toggle(rules.key)}
                >
                  {rules.title}
                </StButton>
                <span className="smg-check-count">{rules.count_text}</span>
              </div>
              {rules.subtitle ? <Caption>{rules.subtitle}</Caption> : null}
              {openGroups.includes(rules.key) && rules.count
                ? rules.tables.map((table) => (
                    <div key={table.index} className="smg-check-table">
                      <Caption>
                        <strong>{table.title}</strong>
                      </Caption>
                      <PreviewTable table={table} name={`check_${rules.key}_${table.index}`} clearance={PREVIEW_CLEARANCE_PX.rules} />
                      <div className="smg-check-foot">
                        <Caption>
                          앞 {table.shown.toLocaleString()}행 · 전체 {table.total.toLocaleString()}행
                        </Caption>
                        <StButton kind="tertiary" onClick={() => setWide({ group: rules.key, table: table.index })}>
                          {texts.check_wide}
                        </StButton>
                        <a className="smg-link" href={checkCsvHref(owner ?? '', picked ?? '', rules.key, table.index)} download>
                          CSV
                        </a>
                      </div>
                    </div>
                  ))
                : null}
            </div>
          ) : null}
          {failure ? <Place kind="error">{failure}</Place> : null}
        </div>
      ) : null}
      <Dialog look="stl" size="lg" title={texts.check_wide ?? '넓게 보기'} open={wide !== null} onClose={() => setWide(null)} name="input_check_wide">
        {wideView.data ? (
          <>
            <Caption>{wideView.data.caption}</Caption>
            <DataTable screen={SCREEN} name="check_wide" table={asTable(wideView.data.table, 560)} label={texts.check_wide ?? ''} fullscreen={false} />
          </>
        ) : wideView.isError ? (
          <Place kind="error">{errorText(wideView.error)}</Place>
        ) : (
          <LoadingLine />
        )}
      </Dialog>
    </div>
  )
}
