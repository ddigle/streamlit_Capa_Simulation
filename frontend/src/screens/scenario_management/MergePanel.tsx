// Purpose: 「월 머지」 — 베이스 · 덧붙일 원본(두 칸) · 월 없는 기준정보 4표 · 덧붙일 월 범위(시작 · 종료) · 겹치는 월 처리와 겹침 수 · 합치기 거부(고칠 칸 바로 아래 — UI-LAY-03) · 저장 전 월별 출처 · 월 축 · 빈 달 · 12개 월표 미리보기(펼침) · 막는 결손 · 값 줄 · 저장 칸.
// 지금 render_scenario_month_merge 의 차례 그대로 — 막히면 그 자리까지 그리고 오류와 잠긴 저장 단추(까닭 풍선 — UI-INP-07)를 세운다. 구획 이름은 바로 위 전환 단추가 말한다(UI-TXT-07).
// 겹치는 월 처리는 원본 리비전 · 월 범위마다 따로 적어 두어 그것을 바꾸면 「겹치면 저장 차단」 으로 돌아간다(지금 칸 key).
import { postJson, type TableData } from '../../api/scenarioMgmt.ts'
import { useMergePreview, type MergePolicy } from '../../api/scenarioDerive.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Caption, Expander, Help, Notice as Place, Segmented, Select, Spinner } from '../../ui/stlike/stlike.tsx'
import { asTable, errorText, SCREEN } from './common.ts'
import { DeriveSaveForm, LockedSave, ValueLines, type SaveAnswer } from './DeriveSave.tsx'
import { SourceBoxes, useDeriveSource } from './DeriveSource.tsx'
import './derive.css'

export function MergePanel(props: { texts: Record<string, string>; canCreate: boolean }) {
  const { texts, canCreate } = props
  const base = useDeriveSource('merge_base')
  const donor = useDeriveSource('merge_donor')
  const pair = base.revision && donor.revision ? { base: base.revision, donor: donor.revision } : null
  const [start, setStart] = useScreenValue<number | null>(SCREEN, `merge_start_${donor.revision ?? ''}`, null)
  const [end, setEnd] = useScreenValue<number | null>(SCREEN, `merge_end_${donor.revision ?? ''}`, null)
  const [policy, setPolicy] = useScreenValue<MergePolicy>(SCREEN, `merge_overlap_${pair?.base ?? ''}_${pair?.donor ?? ''}_${start ?? ''}_${end ?? ''}`, 'reject')
  const request = pair ? { ...pair, start, end, policy } : null
  const preview = useMergePreview(request)
  const data = preview.data
  const requestKey = request ? `${request.base}|${request.donor}|${data?.start ?? ''}|${data?.end ?? ''}|${data?.policy ?? policy}` : ''
  const locked = canCreate ? <LockedSave texts={texts} help={texts.merge_locked_help ?? ''} name="scenario_merge_save_locked" /> : null
  const months = (data?.months ?? []).map((item) => ({ value: String(item.value), label: item.label }))
  const labels = new Map((data?.overlap?.options ?? []).map((item) => [item.label, item.value]))
  const shownPolicy = data?.overlap?.options.find((item) => item.value === (data.policy ?? policy))?.label

  return (
    <div className="smg-derive" data-key="scenario_merge">
      <div className="smg-derive-cols">
        <SourceBoxes source={base} texts={texts} textKey="merge_base" />
        <SourceBoxes source={donor} texts={texts} textKey="merge_donor" />
      </div>
      {request && preview.isError ? <Place kind="error">{errorText(preview.error)}</Place> : null}
      {request && data ? (
        <>
          {data.comparison ? (
            <>
              <h4 className="smg-derive-heading">{texts.merge_comparison}</h4>
              <DataTable screen={SCREEN} name="merge_comparison" table={asTable(data.comparison)} label={texts.merge_comparison ?? ''} />
            </>
          ) : null}
          {data.months ? (
            <>
              <h4 className="smg-derive-heading">{texts.merge_range}</h4>
              <div className="smg-derive-cols">
                <Select label={texts.merge_start ?? ''} options={months} value={String(data.start)} onChange={(value) => setStart(Number(value))} name="merge_start" />
                <Select label={texts.merge_end ?? ''} options={months} value={String(data.end)} onChange={(value) => setEnd(Number(value))} name="merge_end" />
              </div>
            </>
          ) : null}
          {data.overlap && shownPolicy ? (
            // 고르기 · 풍선 · 겹친 달 수를 한 줄에(지금 st.container(horizontal=True, vertical_alignment="bottom")).
            <div className="smg-derive-choice">
              <Segmented
                label={texts.merge_overlap ?? ''}
                options={data.overlap.options.map((item) => item.label)}
                value={shownPolicy}
                onChange={(label) => setPolicy(labels.get(label) ?? 'reject')}
                name="merge_overlap"
              />
              <Help text={texts.merge_overlap_help} />
              <Caption className="smg-derive-count">
                <strong>{texts.merge_overlap_count}</strong> {data.overlap.count.toLocaleString()}개월
              </Caption>
            </div>
          ) : null}
          {data.merge_error ? <Place kind="error">{data.merge_error}</Place> : null}
          {data.sources ? (
            <>
              <h4 className="smg-derive-heading">{texts.merge_sources}</h4>
              <DataTable screen={SCREEN} name="merge_sources" table={asTable(data.sources)} label={texts.merge_sources ?? ''} />
            </>
          ) : null}
          {data.axis ? <Caption>{data.axis}</Caption> : null}
          <ValueLines lines={data.empty ? [data.empty] : []} />
          {data.preview ? <PreviewBox texts={texts} table={data.preview} /> : null}
          {(data.blocking ?? []).map((message) => (
            <Place key={message} kind="error">
              {message}
            </Place>
          ))}
          <ValueLines lines={data.lines} />
          {data.save ? (
            <DeriveSaveForm
              save={data.save}
              texts={texts}
              requestKey={requestKey}
              name="scenario_merge"
              stale={preview.isPlaceholderData}
              send={(name, note) =>
                postJson<SaveAnswer>('/scenario-mgmt/merge', {
                  base: request.base,
                  donor: request.donor,
                  start: data.start ?? null,
                  end: data.end ?? null,
                  policy: data.policy ?? policy,
                  name,
                  note,
                })
              }
            />
          ) : null}
          {data.error ? <Place kind="error">{data.error}</Place> : null}
          {data.locked ? locked : null}
        </>
      ) : request && preview.isFetching ? (
        <Spinner text="" />
      ) : null}
    </div>
  )
}

function PreviewBox(props: { texts: Record<string, string>; table: TableData }) {
  const [open, setOpen] = useScreenValue<boolean>(SCREEN, 'merge_preview_open', true)
  return (
    <Expander label={props.texts.merge_preview ?? ''} open={open} onToggle={setOpen} name="merge_preview">
      <DataTable screen={SCREEN} name="merge_preview" table={asTable(props.table)} label={props.texts.merge_preview ?? ''} />
    </Expander>
  )
}
